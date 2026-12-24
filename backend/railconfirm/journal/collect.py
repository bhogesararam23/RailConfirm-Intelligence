"""Turn one settled journal entry into a submission for operator review.

Nothing is upgraded on the way. The outcome is what the contributor says they saw, so no
label leaves here as ``verified``, and the submission starts at ``pending_review``.
"""

from __future__ import annotations

from datetime import datetime

from railconfirm.data.longitudinal import (
    CensoringReason,
    FinalOutcome,
    LabelConfidence,
    StatusObservation,
    VerificationMethod,
)
from railconfirm.data.prospective import (
    ConsentMetadata,
    ProspectivePassenger,
    ProspectiveSubmission,
)
from railconfirm.domain.prediction import PredictionTarget
from railconfirm.domain.status import NormalizedStatus, parse_status
from railconfirm.journal.models import JournalEntry

SOURCE_ID = "outcome_journal"

_PURPOSES = ["confirmation_probability_research", "model_calibration"]


_ID_PREFIX = "SUB_"


def submission_id_for(pseudonym: str) -> str:
    return f"{_ID_PREFIX}{pseudonym}"


def build_submission(
    entry: JournalEntry, *, now: datetime
) -> ProspectiveSubmission:
    """Map an entry onto the prospective contract under the id reserved for it.

    Collecting an entry twice yields the same id, so the second copy is recognised.
    """
    consent = entry.contribution
    if consent.notice_version is None or consent.consented_at is None:
        raise ValueError("an entry without recorded consent cannot become a submission")
    if consent.submission_id is None:
        raise ValueError("an entry needs its submission id before it can be collected")
    pseudonym = consent.submission_id.removeprefix(_ID_PREFIX)
    return ProspectiveSubmission(
        submission_id=consent.submission_id,
        pseudonym_group_id=pseudonym,
        train_number=entry.journey.train_number,
        journey_date=entry.journey.journey_date,
        boarding_station=entry.journey.boarding_station,
        destination_station=entry.journey.destination_station,
        class_code=entry.journey.class_code,
        quota_code=entry.journey.quota_code,
        consent=ConsentMetadata(
            consent_basis="explicit_opt_in",
            notice_version=consent.notice_version,
            purpose_records=list(_PURPOSES),
            collected_at=consent.consented_at.isoformat(),
        ),
        passengers=[
            _passenger(entry, index, pseudonym, now)
            for index in range(len(entry.original_statuses))
        ],
    )


def _passenger(
    entry: JournalEntry, index: int, pseudonym: str, now: datetime
) -> ProspectivePassenger:
    number = index + 1
    original = parse_status(entry.original_statuses[index])
    observations = []
    for look, group in enumerate(entry.observations, start=1):
        seen = parse_status(group.statuses[index])
        observations.append(
            StatusObservation(
                observation_id=f"{pseudonym}_P{number}_O{look}",
                passenger_record_id=f"{pseudonym}_P{number}",
                observed_at=group.observed_at,
                status_raw=group.statuses[index],
                status_category=seen.normalized,
                status_position=seen.position,
                source_id=SOURCE_ID,
            )
        )
    return ProspectivePassenger(
        passenger_sequence=number,
        original_status_raw=entry.original_statuses[index],
        original_status_category=original.normalized,
        original_status_position=original.position,
        observations=observations,
        outcome=_outcome(entry, index, now),
    )


def _outcome(entry: JournalEntry, index: int, now: datetime) -> FinalOutcome:
    target = PredictionTarget.FINAL_CHART_CNF.value
    recorded = entry.outcome
    final = None if recorded is None else recorded.passengers[index].final_status
    if recorded is None or final is None:
        reason = None if recorded is None else recorded.passengers[index].no_outcome_reason
        return FinalOutcome(
            outcome_target=target,
            outcome_status_raw="CENSORED",
            outcome_category=NormalizedStatus.CENSORED,
            outcome_observed_at=now if recorded is None else recorded.observed_at,
            verification_source=SOURCE_ID,
            verification_method=(
                VerificationMethod.UNKNOWN if recorded is None else recorded.method
            ),
            label_confidence=LabelConfidence.UNVERIFIED,
            is_censored=True,
            censoring_reason=reason or CensoringReason.OUTCOME_MISSING,
        )
    return FinalOutcome(
        outcome_target=target,
        outcome_status_raw=final,
        outcome_category=parse_status(final).normalized,
        outcome_observed_at=recorded.observed_at,
        verification_source=SOURCE_ID,
        verification_method=recorded.method,
        # Someone who says how they read the chart is a better witness than someone who
        # only remembers, and neither has been checked by anyone else.
        label_confidence=(
            LabelConfidence.UNVERIFIED
            if recorded.method is VerificationMethod.PASSENGER_SUBMISSION
            else LabelConfidence.PROVISIONAL
        ),
    )
