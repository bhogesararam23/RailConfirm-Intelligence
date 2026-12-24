"""Outcome journal routes (ADR-0054).

A traveller tracks a booking before its chart is prepared, adds later status checks, and
records what the chart said. Every route is loopback only and refuses unless the journal is
switched on: an entry names a train, a date and a queue position, which is linkable data.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends

from railconfirm.api.dependencies import (
    get_engine,
    require_journal,
    require_local_operator,
)
from railconfirm.api.problems import ApiProblem
from railconfirm.api.v1.schemas import (
    JournalCollectionResponse,
    JournalConsentNotice,
    JournalContribution,
    JournalEnrolRequest,
    JournalEntriesResponse,
    JournalEntryResponse,
    JournalObservation,
    JournalObservationRequest,
    JournalOutcome,
    JournalOutcomeRequest,
    JournalPassenger,
    JournalSummaryResponse,
    JournalWithdrawalResponse,
)
from railconfirm.data.consent_notice import CONSENT_NOTICE_TEXT, CONSENT_NOTICE_VERSION
from railconfirm.data.prospective import get_configured_pseudonym_salt
from railconfirm.domain.exceptions import DatasetValidationError, SecurityError
from railconfirm.domain.journey import make_journey
from railconfirm.inference.engine import InferenceEngine
from railconfirm.journal.models import JournalEntry, JournalProblem
from railconfirm.journal.service import (
    LEFT_BEFORE_COLLECTION,
    JournalService,
    target_event_happened,
)

router = APIRouter(tags=["journal"])

Journal = Annotated[JournalService, Depends(require_journal)]

_STATUS_BY_CODE = {
    "JOURNAL_ENTRY_NOT_FOUND": 404,
    "ALREADY_TRACKED": 409,
    "ALREADY_COLLECTED": 409,
    "OUTCOME_ALREADY_RECORDED": 409,
    "CONTRIBUTION_UNAVAILABLE": 409,
    "COLLECTION_BLOCKED": 409,
}


@contextmanager
def _problems() -> Iterator[None]:
    """Translate journal refusals into the documented error envelope."""
    try:
        yield
    except JournalProblem as exc:
        raise ApiProblem(
            status_code=_STATUS_BY_CODE.get(exc.code, 422), code=exc.code, message=exc.message
        ) from exc
    except (DatasetValidationError, SecurityError) as exc:
        # Raised by the cohort file, not by the entry: a corrupt batch, a failed
        # personal-data scan. Nothing in the journal was changed.
        raise ApiProblem(
            status_code=409, code="COHORT_UNAVAILABLE", message=str(exc)
        ) from exc


def _describe(journal: JournalService, entry: JournalEntry) -> JournalEntryResponse:
    recorded = entry.outcome
    return JournalEntryResponse(
        entry_id=entry.entry_id,
        stage=journal.stage(entry),
        enrolled_at=entry.enrolled_at,
        expires_at=entry.expires_at,
        is_demonstration=entry.is_demonstration,
        **entry.journey.model_dump(),
        target=entry.estimate.target,
        model_version=entry.estimate.model_version,
        registry_status=entry.estimate.registry_status,
        passengers=[
            JournalPassenger(
                original_status=original,
                p_target_event=entry.estimate.passengers[index].p_target_event,
                abstention_reason=entry.estimate.passengers[index].abstention_reason,
                final_status=recorded.passengers[index].final_status if recorded else None,
                no_outcome_reason=(
                    recorded.passengers[index].no_outcome_reason if recorded else None
                ),
                target_event_happened=target_event_happened(entry, index),
            )
            for index, original in enumerate(entry.original_statuses)
        ],
        observations=[
            JournalObservation(observed_at=o.observed_at, statuses=o.statuses)
            for o in entry.observations
        ],
        outcome=(
            JournalOutcome(
                observed_at=recorded.observed_at,
                method=recorded.method,
                corrections=recorded.corrections,
            )
            if recorded
            else None
        ),
        contribution=JournalContribution(
            state=entry.contribution.state,
            notice_version=entry.contribution.notice_version,
            submission_id=entry.contribution.submission_id,
        ),
    )


@router.get(
    "/journal/summary",
    response_model=JournalSummaryResponse,
    summary="Journal settings, counts and the consent notice",
)
def journal_summary(journal: Journal) -> JournalSummaryResponse:
    with _problems():
        entries = journal.entries()
        stages = [journal.stage(e) for e in entries]
        readiness = journal.readiness()
        return JournalSummaryResponse(
            retention_days=journal.retention_days,
            tracked=len(entries),
            waiting=stages.count("waiting"),
            outcome_due=stages.count("outcome_due"),
            recorded=stages.count("recorded"),
            contribution_available=journal.contribution_blocked_by is None,
            contribution_blocked_by=journal.contribution_blocked_by,
            ready_for_collection=readiness.ready,
            consented_waiting=readiness.waiting,
            left_before_collection=journal.store.counter(LEFT_BEFORE_COLLECTION),
            notice=JournalConsentNotice(
                version=CONSENT_NOTICE_VERSION,
                text=CONSENT_NOTICE_TEXT,
                reviewed_by=journal.notice_reviewed_by,
            ),
        )


@router.get(
    "/journal/entries",
    response_model=JournalEntriesResponse,
    summary="Tracked bookings, newest first",
)
def list_entries(journal: Journal) -> JournalEntriesResponse:
    with _problems():
        entries = [_describe(journal, e) for e in journal.entries()]
    return JournalEntriesResponse(entries=entries, count=len(entries))


@router.get(
    "/journal/entries/{entry_id}",
    response_model=JournalEntryResponse,
    summary="One tracked booking",
)
def read_entry(entry_id: str, journal: Journal) -> JournalEntryResponse:
    with _problems():
        return _describe(journal, journal.entry(entry_id))


@router.post(
    "/journal/entries",
    response_model=JournalEntryResponse,
    status_code=201,
    summary="Start tracking a booking",
    description=(
        "Only before the day of travel. The server computes and freezes its own estimate "
        "now; a figure sent by the client is not accepted. Contributing to research is a "
        "separate choice that can only be made here, before the outcome is known."
    ),
)
def enrol(
    request: JournalEnrolRequest,
    journal: Journal,
    engine: Annotated[InferenceEngine, Depends(get_engine)],
) -> JournalEntryResponse:
    with _problems():
        entry = journal.enrol(
            journey=make_journey(**request.journey.model_dump()),
            original_statuses=[p.original_status for p in request.passengers],
            current_statuses=[p.current_status for p in request.passengers],
            observed_at=request.observed_at,
            target=request.target,
            contribute=request.contribute,
            notice_version=request.notice_version,
            engine=engine,
        )
        return _describe(journal, entry)


@router.post(
    "/journal/entries/{entry_id}/observations",
    response_model=JournalEntryResponse,
    status_code=201,
    summary="Add a later status check",
)
def add_observation(
    entry_id: str, request: JournalObservationRequest, journal: Journal
) -> JournalEntryResponse:
    with _problems():
        entry = journal.add_observation(
            entry_id, statuses=request.statuses, observed_at=request.observed_at
        )
        return _describe(journal, entry)


@router.put(
    "/journal/entries/{entry_id}/outcome",
    response_model=JournalEntryResponse,
    summary="Record or correct the outcome",
)
def record_outcome(
    entry_id: str, request: JournalOutcomeRequest, journal: Journal
) -> JournalEntryResponse:
    with _problems():
        entry = journal.record_outcome(
            entry_id,
            passengers=[(p.final_status, p.no_outcome_reason) for p in request.passengers],
            observed_at=request.observed_at,
            method=request.method,
        )
        return _describe(journal, entry)


@router.delete(
    "/journal/entries/{entry_id}/contribution",
    response_model=JournalWithdrawalResponse,
    summary="Withdraw from research, keep tracking",
)
def withdraw_contribution(entry_id: str, journal: Journal) -> JournalWithdrawalResponse:
    with _problems():
        result = journal.withdraw_contribution(entry_id)
    return JournalWithdrawalResponse(entry_id=entry_id, cohort_record=result.contribution)


@router.delete(
    "/journal/entries/{entry_id}",
    response_model=JournalWithdrawalResponse,
    summary="Delete a tracked booking, withdrawing it from research first",
)
def delete_entry(entry_id: str, journal: Journal) -> JournalWithdrawalResponse:
    with _problems():
        result = journal.delete(entry_id)
    return JournalWithdrawalResponse(entry_id=entry_id, cohort_record=result.contribution)


@router.post(
    "/operator/journal/collect",
    response_model=JournalCollectionResponse,
    summary="Move every settled, consented booking into operator review",
    description=(
        "Takes all of them or none. Bookings whose outcome never arrived are included and "
        "marked as missing, so the cohort shows how many went quiet."
    ),
    dependencies=[Depends(require_local_operator)],
)
def collect(journal: Journal) -> JournalCollectionResponse:
    try:
        salt = get_configured_pseudonym_salt()
    except SecurityError as exc:
        raise ApiProblem(
            status_code=409, code="PSEUDONYM_SALT_REQUIRED", message=str(exc)
        ) from exc
    with _problems():
        result = journal.collect(salt=salt)
    return JournalCollectionResponse(
        batch_id=result.batch_id,
        collected=result.collected,
        without_outcome=result.without_outcome,
    )
