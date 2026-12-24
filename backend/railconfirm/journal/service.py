"""Rules of the outcome journal.

The order of events is the point. A booking joins before its chart exists, the estimate is
frozen at that moment, and the choice to contribute is made then too. A journal that let
people add bookings afterwards would fill with the outcomes worth talking about.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from railconfirm.data.consent_notice import CONSENT_NOTICE_VERSION
from railconfirm.data.longitudinal import CensoringReason, VerificationMethod
from railconfirm.data.operator import JOURNAL_BATCH_ID, OperatorService
from railconfirm.data.prospective import derive_pseudonym
from railconfirm.domain.journey import Journey
from railconfirm.domain.passenger import make_observation
from railconfirm.domain.prediction import EVENT_CLASSES_BY_TARGET, PredictionTarget
from railconfirm.domain.status import parse_status
from railconfirm.inference.engine import InferenceEngine
from railconfirm.journal.collect import build_submission, submission_id_for
from railconfirm.journal.models import (
    CANCELLATION_REASONS,
    INDIA_TIME,
    NO_OUTCOME_REASONS,
    OUTCOME_METHODS,
    Contribution,
    ContributionState,
    FrozenEstimate,
    FrozenPassengerEstimate,
    GroupObservation,
    JournalEntry,
    JournalProblem,
    JourneyFacts,
    PassengerOutcome,
    RecordedOutcome,
    canonical_status,
    india_date,
)
from railconfirm.journal.store import JournalStore

OUTCOME_GRACE_DAYS = 7
"""How long after the journey a missing outcome is still expected. After that the booking
is collected with its outcome marked missing, so silence is counted rather than dropped."""

LEFT_BEFORE_COLLECTION = "left_before_collection"


@dataclass(frozen=True)
class CollectionReadiness:
    """What collection would do now. ``blocked_by`` names what stops it, if anything."""

    ready: int
    waiting: int
    blocked_by: str | None


@dataclass(frozen=True)
class CollectionResult:
    batch_id: str
    collected: int
    without_outcome: int


@dataclass(frozen=True)
class WithdrawalResult:
    """``contribution`` is ``none`` when nothing had been collected for research."""

    contribution: str


class JournalService:
    """The only writer of the journal file."""

    def __init__(
        self,
        store: JournalStore,
        *,
        retention_days: int,
        notice_reviewed_by: str | None,
        demonstration: bool,
        operator_service: Callable[[], OperatorService],
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.store = store
        self.retention_days = retention_days
        self.notice_reviewed_by = notice_reviewed_by
        self.demonstration = demonstration
        self._operator_service = operator_service
        self._clock = clock
        self._purge(self.now())

    def now(self) -> datetime:
        return self._clock().astimezone(UTC).replace(microsecond=0)

    # ── Reading ───────────────────────────────────────────────────────────────

    def entries(self) -> list[JournalEntry]:
        now = self.now()
        self._purge(now)
        return self.store.entries(now=now)

    def entry(self, entry_id: str) -> JournalEntry:
        entry = self.store.get(entry_id, now=self.now())
        if entry is None:
            raise JournalProblem(
                "JOURNAL_ENTRY_NOT_FOUND",
                "No tracked booking has this id. It was never here, was deleted, or passed "
                "its retention date.",
            )
        return entry

    @property
    def contribution_blocked_by(self) -> str | None:
        """Why a new booking cannot be offered to the research cohort, or None."""
        if self.demonstration:
            return "demonstration"
        if not self.notice_reviewed_by:
            return "notice_not_reviewed"
        return None

    def stage(self, entry: JournalEntry) -> str:
        """``waiting`` until the chart can exist, then ``outcome_due``, then ``recorded``."""
        if entry.outcome is not None:
            return "recorded"
        return "outcome_due" if self._chart_can_exist(entry.journey.journey_date, self.now()) else "waiting"

    # ── Writing ───────────────────────────────────────────────────────────────

    def enrol(
        self,
        *,
        journey: Journey,
        original_statuses: Sequence[str],
        current_statuses: Sequence[str],
        observed_at: datetime,
        target: PredictionTarget,
        contribute: bool,
        notice_version: str | None,
        engine: InferenceEngine,
    ) -> JournalEntry:
        """Start tracking a booking whose chart has not been prepared."""
        now = self.now()
        if journey.journey_date <= india_date(now):
            raise JournalProblem(
                "TOO_LATE_TO_ENROL",
                "Tracking has to start before the day of travel. A booking added once its "
                "chart may exist would only be added because of how it turned out.",
            )
        if observed_at > now:
            raise JournalProblem(
                "OBSERVATION_IN_FUTURE", "The statuses cannot have been seen in the future."
            )
        contribution = self._consent(journey, contribute, notice_version, now)
        originals = [
            canonical_status(raw, field=f"Passenger {i}'s status as booked")
            for i, raw in enumerate(original_statuses, start=1)
        ]
        currents = [
            canonical_status(raw, field=f"Passenger {i}'s current status")
            for i, raw in enumerate(current_statuses, start=1)
        ]
        entry = JournalEntry(
            entry_id=f"trk_{secrets.token_hex(12)}",
            enrolled_at=now,
            expires_at=datetime.combine(
                journey.journey_date + timedelta(days=self.retention_days),
                time.min,
                tzinfo=INDIA_TIME,
            ),
            is_demonstration=self.demonstration,
            journey=JourneyFacts(
                train_number=journey.train_number,
                journey_date=journey.journey_date,
                boarding_station=journey.boarding_station,
                destination_station=journey.destination_station,
                class_code=journey.class_code,
                quota_code=journey.quota_code,
            ),
            original_statuses=originals,
            observations=[
                GroupObservation(observed_at=observed_at, recorded_at=now, statuses=currents)
            ],
            estimate=_freeze_estimate(
                engine, journey, originals, currents, observed_at=observed_at, now=now, target=target
            ),
            contribution=contribution,
        )
        with self.store.transaction():
            self._purge(now)
            if any(entry.same_booking(other) for other in self.store.entries(now=now)):
                raise JournalProblem(
                    "ALREADY_TRACKED",
                    "This booking is already being tracked. Counting it twice would weigh one "
                    "ticket as two.",
                )
            self.store.put(entry)
        return entry

    def add_observation(
        self, entry_id: str, *, statuses: Sequence[str], observed_at: datetime
    ) -> JournalEntry:
        """Record a later look at the booking, before its outcome is recorded."""
        now = self.now()
        with self.store.transaction():
            entry = self._writable(entry_id)
            if entry.outcome is not None:
                raise JournalProblem(
                    "OUTCOME_ALREADY_RECORDED",
                    "The outcome is recorded, so no more status checks can be added.",
                )
            self._expect_every_passenger(entry, len(statuses))
            self._expect_newer(entry, observed_at, now)
            if india_date(observed_at) > entry.journey.journey_date:
                raise JournalProblem(
                    "AFTER_JOURNEY", "This check is dated after the journey."
                )
            readable = [
                canonical_status(raw, field=f"Passenger {i}'s status")
                for i, raw in enumerate(statuses, start=1)
            ]
            updated = entry.model_copy(
                update={
                    "observations": [
                        *entry.observations,
                        GroupObservation(
                            observed_at=observed_at, recorded_at=now, statuses=readable
                        ),
                    ]
                }
            )
            self.store.put(updated)
        return updated

    def record_outcome(
        self,
        entry_id: str,
        *,
        passengers: Sequence[tuple[str | None, CensoringReason | None]],
        observed_at: datetime,
        method: VerificationMethod,
    ) -> JournalEntry:
        """Record, or correct, what the chart said for every passenger."""
        if method not in OUTCOME_METHODS:
            raise JournalProblem(
                "UNSUPPORTED_METHOD", "This is not a way a traveller can learn the outcome."
            )
        now = self.now()
        with self.store.transaction():
            entry = self._writable(entry_id)
            self._expect_every_passenger(entry, len(passengers))
            self._expect_newer(entry, observed_at, now, allow_equal=True)
            outcomes = [
                self._passenger_outcome(entry, i, status, reason, observed_at)
                for i, (status, reason) in enumerate(passengers, start=1)
            ]
            updated = entry.model_copy(
                update={
                    "outcome": RecordedOutcome(
                        observed_at=observed_at,
                        recorded_at=now,
                        method=method,
                        passengers=outcomes,
                        corrections=0 if entry.outcome is None else entry.outcome.corrections + 1,
                    )
                }
            )
            self.store.put(updated)
        return updated

    def withdraw_contribution(self, entry_id: str) -> WithdrawalResult:
        """Take a booking out of research and keep tracking it here."""
        now = self.now()
        with self.store.transaction():
            entry = self.entry(entry_id)
            result = self._withdraw(entry)
            if entry.contribution.state is not ContributionState.NONE:
                self._update_contribution(
                    entry, state=ContributionState.WITHDRAWN, withdrawn_at=now
                )
        return result

    def delete(self, entry_id: str) -> WithdrawalResult:
        """Forget a booking, withdrawing it from research first."""
        with self.store.transaction():
            entry = self.entry(entry_id)
            # The entry holds the only link to the contribution, so a withdrawal that
            # fails must leave it in place to be tried again.
            result = self._withdraw(entry)
            self.store.delete(entry_id)
        return result

    # ── Collection ────────────────────────────────────────────────────────────

    def readiness(self) -> CollectionReadiness:
        now = self.now()
        consented = [
            e
            for e in self.entries()
            if e.contribution.state is ContributionState.CONSENTED and not e.is_demonstration
        ]
        ready = sum(1 for e in consented if self._is_settled(e, now))
        return CollectionReadiness(
            ready=ready,
            waiting=len(consented) - ready,
            blocked_by=self.contribution_blocked_by,
        )

    def collect(self, *, salt: str) -> CollectionResult:
        """Hand every settled, consented booking to operator review.

        All of them or none: letting the operator pick would put the selection back that
        advance enrolment took out.
        """
        blocked = self.contribution_blocked_by
        if blocked is not None:
            raise JournalProblem(
                "COLLECTION_BLOCKED",
                "A demonstration server never collects bookings for research."
                if blocked == "demonstration"
                else "No one has recorded a review of the consent notice "
                "(RAILCONFIRM_CONSENT_NOTICE_REVIEWED_BY), so nothing can be collected.",
            )
        now = self.now()
        # The id is committed to the journal before the cohort file is written. Should the
        # process stop in between, a withdrawal can still find what was collected, and the
        # next run finishes under the same id even if the salt has changed.
        with self.store.transaction():
            self._purge(now)
            for entry in self._due(now):
                if entry.contribution.submission_id is None:
                    pseudonym = derive_pseudonym(entry.entry_id, salt=salt)
                    self._update_contribution(entry, submission_id=submission_id_for(pseudonym))
        with self.store.transaction():
            due = [e for e in self._due(now) if e.contribution.submission_id is not None]
            if due:
                self._operator_service().append_journal_submissions(
                    [build_submission(e, now=now) for e in due]
                )
            for entry in due:
                self._update_contribution(
                    entry, state=ContributionState.SUBMITTED, batch_id=JOURNAL_BATCH_ID
                )
        return CollectionResult(
            batch_id=JOURNAL_BATCH_ID,
            collected=len(due),
            without_outcome=sum(1 for e in due if e.outcome is None),
        )

    # ── Rules ─────────────────────────────────────────────────────────────────

    def _due(self, now: datetime) -> list[JournalEntry]:
        """Consented bookings that are settled and not yet handed over."""
        return [
            e
            for e in self.store.entries(now=now)
            if e.contribution.state is ContributionState.CONSENTED
            and not e.is_demonstration
            and self._is_settled(e, now)
        ]

    def _update_contribution(self, entry: JournalEntry, **changes: Any) -> None:
        contribution = entry.contribution.model_copy(update=changes)
        self.store.put(entry.model_copy(update={"contribution": contribution}))

    def _consent(
        self, journey: Journey, contribute: bool, notice_version: str | None, now: datetime
    ) -> Contribution:
        if not contribute:
            return Contribution()
        if self.contribution_blocked_by is not None:
            raise JournalProblem(
                "CONTRIBUTION_UNAVAILABLE",
                "This server is not accepting research contributions. The booking can still "
                "be tracked privately.",
            )
        if notice_version != CONSENT_NOTICE_VERSION:
            raise JournalProblem(
                "NOTICE_VERSION_MISMATCH",
                f"Consent has to name the notice that was shown (version "
                f"{CONSENT_NOTICE_VERSION}).",
            )
        if self._chart_can_exist(journey.journey_date, now):
            raise JournalProblem(
                "TOO_LATE_TO_CONTRIBUTE",
                "The chart may already be prepared, so this booking can no longer join the "
                "research. It can still be tracked privately: untick the research box.",
            )
        return Contribution(
            state=ContributionState.CONSENTED, notice_version=notice_version, consented_at=now
        )

    def _writable(self, entry_id: str) -> JournalEntry:
        entry = self.entry(entry_id)
        if entry.contribution.submission_id is not None:
            raise JournalProblem(
                "ALREADY_COLLECTED",
                "This booking was collected for research review, so it can no longer be "
                "changed. It can still be withdrawn or deleted.",
            )
        return entry

    @staticmethod
    def _expect_every_passenger(entry: JournalEntry, supplied: int) -> None:
        expected = len(entry.original_statuses)
        if supplied != expected:
            raise JournalProblem(
                "PASSENGER_COUNT_MISMATCH",
                f"This booking has {expected} passenger(s); {supplied} were given.",
            )

    @staticmethod
    def _expect_newer(
        entry: JournalEntry, observed_at: datetime, now: datetime, *, allow_equal: bool = False
    ) -> None:
        if observed_at > now:
            raise JournalProblem(
                "OBSERVATION_IN_FUTURE", "This cannot have been seen in the future."
            )
        latest = entry.observations[-1].observed_at
        if observed_at < latest or (observed_at == latest and not allow_equal):
            raise JournalProblem(
                "OBSERVATION_OUT_OF_ORDER",
                "This is not later than the last status check already recorded.",
            )

    @staticmethod
    def _chart_can_exist(journey_date: date, instant: datetime) -> bool:
        """Charts for early trains are prepared the evening before the journey date."""
        return india_date(instant) >= journey_date - timedelta(days=1)

    def _passenger_outcome(
        self,
        entry: JournalEntry,
        number: int,
        status: str | None,
        reason: CensoringReason | None,
        observed_at: datetime,
    ) -> PassengerOutcome:
        if (status is None) == (reason is None):
            raise JournalProblem(
                "INCOMPLETE_OUTCOME",
                f"Passenger {number} needs either a final status or the reason there is none.",
            )
        if reason is not None:
            if reason not in NO_OUTCOME_REASONS:
                raise JournalProblem(
                    "UNSUPPORTED_REASON", f"Passenger {number}'s reason cannot be recorded here."
                )
            if reason in CANCELLATION_REASONS or self._chart_can_exist(entry.journey.journey_date, observed_at):
                return PassengerOutcome(no_outcome_reason=reason)
        elif self._chart_can_exist(entry.journey.journey_date, observed_at):
            assert status is not None
            return PassengerOutcome(
                final_status=canonical_status(status, field=f"Passenger {number}'s final status")
            )
        raise JournalProblem(
            "TOO_EARLY_FOR_CHART",
            "The final chart cannot exist earlier than the day before the journey. Record this "
            "as a status check instead.",
        )

    @staticmethod
    def _is_settled(entry: JournalEntry, now: datetime) -> bool:
        """Ready to collect: the journey is over and the outcome is known or overdue."""
        days_after = (india_date(now) - entry.journey.journey_date).days
        return days_after >= 1 if entry.outcome is not None else days_after > OUTCOME_GRACE_DAYS

    def _withdraw(self, entry: JournalEntry) -> WithdrawalResult:
        submission_id = entry.contribution.submission_id
        if submission_id is not None:
            result = self._operator_service().withdraw_journal_submission(submission_id)
            if result != "not_found":
                return WithdrawalResult(result)
            if entry.contribution.state is not ContributionState.CONSENTED:
                return WithdrawalResult(result)
        if entry.contribution.state is ContributionState.CONSENTED:
            self.store.increment(LEFT_BEFORE_COLLECTION)
        return WithdrawalResult("none")

    def _purge(self, now: datetime) -> None:
        with self.store.lock:
            lost = self.store.purge(now=now)
            if lost:
                self.store.increment(LEFT_BEFORE_COLLECTION, lost)


def target_event_happened(entry: JournalEntry, index: int) -> bool | None:
    """Whether the event the estimate was about came true, or None when nobody knows."""
    if entry.outcome is None:
        return None
    final = entry.outcome.passengers[index].final_status
    if final is None:
        return None
    return parse_status(final).normalized.value in EVENT_CLASSES_BY_TARGET[entry.estimate.target]


def _freeze_estimate(
    engine: InferenceEngine,
    journey: Journey,
    originals: Sequence[str],
    currents: Sequence[str],
    *,
    observed_at: datetime,
    now: datetime,
    target: PredictionTarget,
) -> FrozenEstimate:
    """Ask the engine again, here, rather than trust a number sent by the browser."""
    inputs: list[dict[str, Any]] = [
        {
            "passenger_id": f"P{number}",
            "original_obs": make_observation(
                raw_status=original, source="manual_entry", observed_at=None, ingested_at=now
            ),
            "current_obs": make_observation(
                raw_status=current, source="manual_entry", observed_at=observed_at, ingested_at=now
            ),
        }
        for number, (original, current) in enumerate(zip(originals, currents, strict=True), 1)
    ]
    record = engine.predict(
        journey=journey, passenger_inputs=inputs, prediction_at=now, target=target
    )
    event = EVENT_CLASSES_BY_TARGET[target.value]
    return FrozenEstimate(
        target=target.value,
        model_version=record.model_version,
        registry_status=engine.registry.resolve(target).status.value,
        computed_at=now,
        passengers=[
            FrozenPassengerEstimate(
                p_target_event=outcome.probability_of(event),
                abstention_reason=(
                    outcome.abstention_reason.value if outcome.abstention_reason else None
                ),
            )
            for outcome in record.passenger_outcomes
        ],
    )


__all__ = [
    "OUTCOME_GRACE_DAYS",
    "CollectionReadiness",
    "CollectionResult",
    "JournalService",
    "WithdrawalResult",
    "target_event_happened",
]
