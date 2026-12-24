"""What the outcome journal remembers about one booking.

There is no free-text field anywhere in an entry. Statuses are accepted only when the
verified mapping reads them, everything else is a code, a clock or an enumerated choice,
so a name or a PNR has nowhere to go.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict

from railconfirm.data.longitudinal import CensoringReason, VerificationMethod
from railconfirm.domain.exceptions import RailConfirmError
from railconfirm.domain.status import TARGET_ELIGIBLE_STATUSES, parse_status

INDIA_TIME = timezone(timedelta(hours=5, minutes=30), "IST")
"""Journey dates are Indian railway dates, so "today" is decided on this clock."""

# The longest waiting lists run to a few hundred. The cap leaves room and still refuses a
# ten-digit PNR typed after "WL", which the status pattern alone would accept.
MAX_QUEUE_POSITION = 9_999

OUTCOME_METHODS: tuple[VerificationMethod, ...] = (
    VerificationMethod.CHART_SNAPSHOT,
    VerificationMethod.SMS_CONFIRMATION,
    VerificationMethod.STATUS_ENQUIRY,
    VerificationMethod.PASSENGER_SUBMISSION,
)

CANCELLATION_REASONS: tuple[CensoringReason, ...] = (
    CensoringReason.USER_CANCELLED,
    CensoringReason.TRAIN_CANCELLED,
)

NO_OUTCOME_REASONS: tuple[CensoringReason, ...] = (
    *CANCELLATION_REASONS,
    CensoringReason.CHART_NOT_RECORDED,
)


class JournalProblem(RailConfirmError):
    """A journal request that cannot be honoured, with a stable code for the client."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ContributionState(str, Enum):
    """Where a booking stands with the research cohort."""

    NONE = "none"
    CONSENTED = "consented"
    SUBMITTED = "submitted"
    WITHDRAWN = "withdrawn"


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class JourneyFacts(_Record):
    train_number: str
    journey_date: date
    boarding_station: str
    destination_station: str
    class_code: str
    quota_code: str


class GroupObservation(_Record):
    """One look at the whole booking: a status per passenger, in passenger order."""

    observed_at: datetime
    recorded_at: datetime
    statuses: list[str]


class FrozenPassengerEstimate(_Record):
    p_target_event: float | None = None
    abstention_reason: str | None = None


class FrozenEstimate(_Record):
    """What this server answered when tracking began. Never recomputed."""

    target: str
    model_version: str
    registry_status: str
    computed_at: datetime
    passengers: list[FrozenPassengerEstimate]


class PassengerOutcome(_Record):
    """Exactly one of a final status, or the reason there is none."""

    final_status: str | None = None
    no_outcome_reason: CensoringReason | None = None


class RecordedOutcome(_Record):
    observed_at: datetime
    recorded_at: datetime
    method: VerificationMethod
    passengers: list[PassengerOutcome]
    corrections: int = 0


class Contribution(_Record):
    state: ContributionState = ContributionState.NONE
    notice_version: str | None = None
    consented_at: datetime | None = None
    batch_id: str | None = None
    submission_id: str | None = None
    withdrawn_at: datetime | None = None


class JournalEntry(_Record):
    entry_id: str
    enrolled_at: datetime
    expires_at: datetime
    is_demonstration: bool
    journey: JourneyFacts
    original_statuses: list[str]
    observations: list[GroupObservation]
    estimate: FrozenEstimate
    outcome: RecordedOutcome | None = None
    contribution: Contribution = Contribution()

    def same_booking(self, other: JournalEntry) -> bool:
        """True when both describe one ticket, as far as the recorded fields can say."""
        return (
            self.journey == other.journey and self.original_statuses == other.original_statuses
        )


def india_date(instant: datetime) -> date:
    return instant.astimezone(INDIA_TIME).date()


def canonical_status(raw: str, *, field: str) -> str:
    """Return a status the verified mapping reads as CNF, RAC or WL, or refuse it.

    The rejected text is not echoed: the likeliest wrong input is a name or a PNR.
    """
    parsed = parse_status(raw)
    if parsed.normalized not in TARGET_ELIGIBLE_STATUSES or parsed.parse_note:
        raise JournalProblem(
            "UNREADABLE_STATUS",
            f"{field} is not a CNF, RAC or waitlist status this project can read "
            "(for example GNWL/12, RAC 4 or CNF). A cancelled ticket is recorded as an "
            "outcome instead.",
        )
    if parsed.position is not None and parsed.position > MAX_QUEUE_POSITION:
        raise JournalProblem(
            "UNREADABLE_STATUS",
            f"{field} has a queue position above {MAX_QUEUE_POSITION}, which no waiting list "
            "reaches. Enter the status, not a booking number.",
        )
    return raw.strip().upper()
