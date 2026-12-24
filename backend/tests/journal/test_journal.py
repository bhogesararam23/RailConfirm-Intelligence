"""Outcome journal rules, API and the path from a tracked booking to a training row.

Every booking here is invented. Nothing in this file is railway data.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from railconfirm.api.app import create_app
from railconfirm.config import REPO_ROOT, Settings
from railconfirm.data.consent_notice import CONSENT_NOTICE_TEXT, CONSENT_NOTICE_VERSION
from railconfirm.data.longitudinal import (
    LabelConfidence,
    create_point_in_time_snapshot,
    load_longitudinal_dataset,
)
from railconfirm.data.operator import JOURNAL_BATCH_ID, OperatorService
from railconfirm.data.prospective import ProspectiveBatch, ReviewStatus
from railconfirm.data.validator import validate_dataset
from railconfirm.inference.engine import InferenceEngine
from railconfirm.journal import JournalService, JournalStore
from railconfirm.journal.models import ContributionState
from railconfirm.journal.service import LEFT_BEFORE_COLLECTION

SALT = "test-only-salt-that-is-long-enough-0123456789"
START = datetime(2026, 10, 21, 8, 0, tzinfo=UTC)
JOURNEY_DATE = date(2026, 11, 15)


class Clock:
    """A clock the test moves, so "after the journey" does not mean waiting for it."""

    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def at(self, day: date, hour: int = 12) -> datetime:
        self.now = datetime(day.year, day.month, day.day, hour, tzinfo=UTC)
        return self.now


class Desk:
    """An application with its journal, operator workspace and movable clock."""

    def __init__(self, tmp_path: Path, *, reviewed_by: str | None, demonstration: bool) -> None:
        self.clock = Clock()
        self.operator = OperatorService.from_directory(tmp_path / "operator")
        self.path = tmp_path / "journal.sqlite3"
        self.journal = JournalService(
            JournalStore(self.path),
            retention_days=60,
            notice_reviewed_by=reviewed_by,
            demonstration=demonstration,
            operator_service=lambda: self.operator,
            clock=self.clock,
        )
        self.app = create_app(
            operator_enabled=True, operator_service=self.operator, journal=self.journal
        )
        self.api = TestClient(self.app)

    def enrol(self, *, expect: int = 201, **overrides) -> dict:
        body = {
            "journey": {
                "train_number": "12301",
                "journey_date": JOURNEY_DATE.isoformat(),
                "boarding_station": "NDLS",
                "destination_station": "HWH",
                "class_code": "SL",
                "quota_code": "GN",
            },
            "passengers": [
                {"original_status": "GNWL/45", "current_status": "GNWL/12"},
                {"original_status": "GNWL/46", "current_status": "GNWL/13"},
            ],
            "observed_at": self.clock.now.isoformat(),
        }
        body["journey"] |= overrides.pop("journey", {})
        body |= overrides
        response = self.api.post("/v1/journal/entries", json=body)
        assert response.status_code == expect, response.text
        return response.json()

    def contribute(self, **overrides) -> dict:
        return self.enrol(contribute=True, notice_version=CONSENT_NOTICE_VERSION, **overrides)

    def outcome(self, entry_id: str, *finals: str | dict, expect: int = 200, **overrides) -> dict:
        body = {
            "observed_at": self.clock.now.isoformat(),
            "method": "chart_snapshot",
            "passengers": [f if isinstance(f, dict) else {"final_status": f} for f in finals],
        } | overrides
        response = self.api.put(f"/v1/journal/entries/{entry_id}/outcome", json=body)
        assert response.status_code == expect, response.text
        return response.json()

    def collect(self, *, expect: int = 200) -> dict:
        response = self.api.post("/v1/operator/journal/collect")
        assert response.status_code == expect, response.text
        return response.json()

    def cohort(self) -> ProspectiveBatch:
        return ProspectiveBatch.load(self.operator.workspace.get_batch_path(JOURNAL_BATCH_ID))


def code_of(body: dict) -> str:
    return body["details"][0]["code"]


@pytest.fixture(autouse=True)
def _salt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAILCONFIRM_PSEUDONYM_SALT", SALT)


@pytest.fixture
def desk(tmp_path: Path) -> Desk:
    return Desk(tmp_path, reviewed_by="maintainer", demonstration=False)


# ── The switch and the boundary ────────────────────────────────────────────────


def test_the_journal_is_off_by_default() -> None:
    client = TestClient(create_app())
    response = client.get("/v1/journal/summary")
    assert response.status_code == 403
    assert code_of(response.json()) == "JOURNAL_DISABLED"
    assert client.get("/v1/health").json()["outcome_journal"] == {}


def test_health_says_when_the_journal_is_on(desk: Desk) -> None:
    assert desk.api.get("/v1/health").json()["outcome_journal"] == {
        "enabled": True,
        "retention_days": 60,
    }


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/v1/journal/summary"),
        ("GET", "/v1/journal/entries"),
        ("POST", "/v1/journal/entries"),
        ("DELETE", "/v1/journal/entries/trk_1"),
        ("POST", "/v1/operator/journal/collect"),
    ],
)
def test_every_route_refuses_another_machine(desk: Desk, method: str, path: str) -> None:
    remote = TestClient(desk.app, client=("192.168.1.20", 50000))
    response = remote.request(method, path, json={})
    assert response.status_code == 403
    assert code_of(response.json()) in {"LOCAL_JOURNAL_REQUIRED", "LOCAL_OPERATOR_REQUIRED"}


def test_the_configured_application_opens_and_closes_its_own_journal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from railconfirm.api import app as app_module

    monkeypatch.setattr(app_module.settings, "outcome_journal", True)
    monkeypatch.setattr(app_module.settings, "storage_dir", tmp_path / "storage")
    monkeypatch.setattr(app_module.settings, "operator_dir", tmp_path / "operator")
    with TestClient(create_app()) as client:
        summary = client.get("/v1/journal/summary").json()
        assert summary["tracked"] == 0
        assert summary["contribution_blocked_by"] == "notice_not_reviewed"
        journal = client.app.state.journal
        assert journal._operator_service().workspace.root == (tmp_path / "operator").resolve()
    with pytest.raises(sqlite3.ProgrammingError):
        journal.entries()


def test_a_browser_may_send_the_outcome(desk: Desk) -> None:
    """PUT is preflighted. Without it in the CORS list the page could never save."""
    response = desk.api.options(
        "/v1/journal/entries/trk_1/outcome",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert "PUT" in response.headers["access-control-allow-methods"]


@pytest.mark.parametrize("days", [0, 13, 366])
def test_a_retention_window_outside_the_bounds_is_refused(days: int) -> None:
    with pytest.raises(ValueError, match="JOURNAL_RETENTION_DAYS"):
        Settings(journal_retention_days=days, _env_file=None)


def test_a_blank_reviewer_is_no_reviewer() -> None:
    assert Settings(consent_notice_reviewed_by="  ", _env_file=None).consent_notice_reviewed_by is None


# ── Enrolment ──────────────────────────────────────────────────────────────────


def test_tracking_starts_with_a_frozen_answer_and_no_outcome(desk: Desk) -> None:
    entry = desk.enrol()
    assert entry["stage"] == "waiting"
    assert entry["contribution"]["state"] == "none"
    assert entry["registry_status"] == "no_active_version"
    assert entry["passengers"][0]["p_target_event"] is None
    assert entry["passengers"][0]["abstention_reason"] == "no_trained_model"
    assert entry["passengers"][0]["target_event_happened"] is None
    # Kept until sixty days after the journey, on the Indian calendar.
    assert entry["expires_at"].startswith("2027-01-14T00:00:00+05:30")


def test_a_client_cannot_supply_the_estimate(desk: Desk) -> None:
    entry = desk.enrol(p_target_event=0.99, estimate={"p_target_event": 0.99})
    assert entry["passengers"][0]["p_target_event"] is None


@pytest.mark.parametrize(
    ("now", "allowed"),
    [
        # 18:00 UTC on the 13th is 23:30 on the 13th in India: two days to go.
        (datetime(2026, 11, 13, 18, 0, tzinfo=UTC), True),
        # 19:00 UTC on the 14th is already 00:30 on the 15th in India.
        (datetime(2026, 11, 14, 19, 0, tzinfo=UTC), False),
        (datetime(2026, 11, 20, 8, 0, tzinfo=UTC), False),
    ],
)
def test_a_booking_must_join_before_the_day_of_travel_in_india(
    desk: Desk, now: datetime, allowed: bool
) -> None:
    desk.clock.now = now
    body = desk.enrol(expect=201 if allowed else 422)
    if not allowed:
        assert code_of(body) == "TOO_LATE_TO_ENROL"


@pytest.mark.parametrize(
    "status", ["RAM KUMAR", "2345678901", "WL2345678901", "CKWL/4", "CAN", "GNWL/0", "a@b.co"]
)
def test_text_that_is_not_a_readable_status_is_refused_and_not_repeated(
    desk: Desk, status: str
) -> None:
    body = desk.enrol(
        expect=422, passengers=[{"original_status": "GNWL/4", "current_status": status}]
    )
    assert code_of(body) == "UNREADABLE_STATUS"
    assert status not in str(body)
    assert desk.journal.entries() == []


def test_the_same_ticket_is_not_tracked_twice(desk: Desk) -> None:
    desk.enrol()
    assert code_of(desk.enrol(expect=409)) == "ALREADY_TRACKED"
    desk.enrol(journey={"train_number": "12302"})
    assert len(desk.journal.entries()) == 2


def test_a_status_seen_tomorrow_is_refused(desk: Desk) -> None:
    later = (desk.clock.now + timedelta(minutes=1)).isoformat()
    assert code_of(desk.enrol(expect=422, observed_at=later)) == "OBSERVATION_IN_FUTURE"


# ── Consent ────────────────────────────────────────────────────────────────────


def test_the_notice_in_code_is_the_notice_in_the_protocol() -> None:
    protocol = REPO_ROOT / "docs" / "data" / "PROSPECTIVE_COLLECTION_PROTOCOL.md"
    assert CONSENT_NOTICE_TEXT in protocol.read_text(encoding="utf-8")


def test_contribution_waits_for_a_named_review_of_the_notice(tmp_path: Path) -> None:
    desk = Desk(tmp_path, reviewed_by=None, demonstration=False)
    summary = desk.api.get("/v1/journal/summary").json()
    assert summary["contribution_available"] is False
    assert summary["contribution_blocked_by"] == "notice_not_reviewed"
    body = desk.enrol(expect=409, contribute=True, notice_version=CONSENT_NOTICE_VERSION)
    assert code_of(body) == "CONTRIBUTION_UNAVAILABLE"
    assert code_of(desk.collect(expect=409)) == "COLLECTION_BLOCKED"
    desk.enrol()  # private tracking still works


@pytest.mark.parametrize("version", [None, "2025.9"])
def test_consent_must_name_the_notice_that_was_shown(desk: Desk, version: str | None) -> None:
    body = desk.enrol(expect=422, contribute=True, notice_version=version)
    assert code_of(body) == "NOTICE_VERSION_MISMATCH"


def test_consent_closes_when_the_first_chart_can_exist(desk: Desk) -> None:
    """The evening before travel an early train's chart may already be on the wall."""
    desk.clock.at(JOURNEY_DATE - timedelta(days=1), hour=14)
    body = desk.enrol(expect=422, contribute=True, notice_version=CONSENT_NOTICE_VERSION)
    assert code_of(body) == "TOO_LATE_TO_CONTRIBUTE"
    desk.enrol()  # private tracking is still open
    desk.clock.at(JOURNEY_DATE - timedelta(days=2))
    desk.contribute(journey={"train_number": "12302"})


# ── Later checks and the outcome ───────────────────────────────────────────────


def test_checks_are_kept_in_order_and_cover_every_passenger(desk: Desk) -> None:
    entry_id = desk.enrol()["entry_id"]
    url = f"/v1/journal/entries/{entry_id}/observations"
    seen = desk.clock.at(date(2026, 11, 1)).isoformat()

    short = desk.api.post(url, json={"statuses": ["RAC 4"], "observed_at": seen})
    assert code_of(short.json()) == "PASSENGER_COUNT_MISMATCH"

    added = desk.api.post(url, json={"statuses": ["RAC 4", "gnwl/2"], "observed_at": seen})
    assert added.status_code == 201
    assert added.json()["observations"][-1]["statuses"] == ["RAC 4", "GNWL/2"]

    again = desk.api.post(url, json={"statuses": ["RAC 4", "GNWL/2"], "observed_at": seen})
    assert code_of(again.json()) == "OBSERVATION_OUT_OF_ORDER"

    future = (desk.clock.now + timedelta(hours=1)).isoformat()
    ahead = desk.api.post(url, json={"statuses": ["RAC 4", "GNWL/2"], "observed_at": future})
    assert code_of(ahead.json()) == "OBSERVATION_IN_FUTURE"

    seen = desk.clock.at(date(2026, 11, 17)).isoformat()
    late = desk.api.post(url, json={"statuses": ["CNF", "CNF"], "observed_at": seen})
    assert code_of(late.json()) == "AFTER_JOURNEY"


def test_the_chart_cannot_be_read_before_it_exists(desk: Desk) -> None:
    entry_id = desk.enrol()["entry_id"]
    desk.clock.at(JOURNEY_DATE - timedelta(days=2))
    assert code_of(desk.outcome(entry_id, "CNF", "CNF", expect=422)) == "TOO_EARLY_FOR_CHART"
    # A cancellation can happen at any time.
    cancelled = {"no_outcome_reason": "user_cancelled"}
    assert desk.outcome(entry_id, cancelled, cancelled)["stage"] == "recorded"


def test_the_outcome_is_compared_with_the_event_that_was_estimated(desk: Desk) -> None:
    desk.clock.now = START
    cnf = desk.enrol()["entry_id"]
    either = desk.enrol(
        journey={"train_number": "12302"}, target="final_chart_cnf_or_rac"
    )["entry_id"]
    desk.clock.at(JOURNEY_DATE - timedelta(days=1))
    assert desk.api.get(f"/v1/journal/entries/{cnf}").json()["stage"] == "outcome_due"

    first = desk.outcome(cnf, "CNF", "RAC 4")
    second = desk.outcome(either, "RAC 4", "WL 3")
    assert [p["target_event_happened"] for p in first["passengers"]] == [True, False]
    assert [p["target_event_happened"] for p in second["passengers"]] == [True, False]


def test_an_outcome_can_be_corrected_and_says_so(desk: Desk) -> None:
    entry_id = desk.enrol()["entry_id"]
    desk.clock.at(JOURNEY_DATE)
    assert desk.outcome(entry_id, "CNF", "CNF")["outcome"]["corrections"] == 0
    fixed = desk.outcome(entry_id, "CNF", {"no_outcome_reason": "chart_not_recorded"})
    assert fixed["outcome"]["corrections"] == 1
    assert fixed["passengers"][1]["target_event_happened"] is None
    more = desk.api.post(
        f"/v1/journal/entries/{entry_id}/observations",
        json={"statuses": ["CNF", "CNF"], "observed_at": desk.clock.now.isoformat()},
    )
    assert code_of(more.json()) == "OUTCOME_ALREADY_RECORDED"


@pytest.mark.parametrize(
    ("passenger", "code"),
    [
        ({}, "INCOMPLETE_OUTCOME"),
        ({"final_status": "CNF", "no_outcome_reason": "user_cancelled"}, "INCOMPLETE_OUTCOME"),
        ({"no_outcome_reason": "contradictory_source"}, "UNSUPPORTED_REASON"),
        ({"final_status": "maybe"}, "UNREADABLE_STATUS"),
    ],
)
def test_an_ambiguous_outcome_is_refused(desk: Desk, passenger: dict, code: str) -> None:
    entry_id = desk.enrol()["entry_id"]
    desk.clock.at(JOURNEY_DATE)
    assert code_of(desk.outcome(entry_id, "CNF", passenger, expect=422)) == code


def test_a_traveller_cannot_claim_operator_attestation(desk: Desk) -> None:
    entry_id = desk.enrol()["entry_id"]
    desk.clock.at(JOURNEY_DATE)
    body = desk.outcome(entry_id, "CNF", "CNF", method="operator_attestation", expect=422)
    assert code_of(body) == "UNSUPPORTED_METHOD"


# ── Retention and deletion ─────────────────────────────────────────────────────


def test_an_expired_booking_leaves_the_file_and_only_a_count_remains(desk: Desk) -> None:
    desk.contribute()
    desk.enrol(journey={"train_number": "12302"})
    desk.clock.at(JOURNEY_DATE + timedelta(days=61))
    summary = desk.api.get("/v1/journal/summary").json()
    assert summary["tracked"] == 0
    assert summary["left_before_collection"] == 1  # the private one is nobody's business
    rows = desk.journal.store._connection.execute("SELECT * FROM journal_entries").fetchall()
    assert rows == []


def test_deleting_a_private_booking_forgets_it(desk: Desk) -> None:
    entry_id = desk.enrol()["entry_id"]
    gone = desk.api.delete(f"/v1/journal/entries/{entry_id}")
    assert gone.json() == {"entry_id": entry_id, "cohort_record": "none"}
    for method in ("GET", "DELETE"):
        response = desk.api.request(method, f"/v1/journal/entries/{entry_id}")
        assert response.status_code == 404
    assert desk.journal.store.counter(LEFT_BEFORE_COLLECTION) == 0


def test_a_failed_write_changes_nothing(desk: Desk, monkeypatch: pytest.MonkeyPatch) -> None:
    desk.contribute()
    desk.clock.at(JOURNEY_DATE + timedelta(days=8))

    def fail(_: object) -> list[str]:
        raise OSError("disk full")

    monkeypatch.setattr(desk.operator, "append_journal_submissions", fail)
    with pytest.raises(OSError):
        desk.journal.collect(salt=SALT)
    assert desk.journal.entries()[0].contribution.state.value == "consented"


def test_a_damaged_row_is_reported_without_its_content(desk: Desk) -> None:
    desk.enrol()
    desk.journal.store._connection.execute(
        "UPDATE journal_entries SET payload_json = replace(payload_json, 'GNWL/45', '')"
    )
    desk.journal.store._connection.execute(
        """UPDATE journal_entries SET payload_json = '{"entry_id": "SECRET"}'"""
    )
    response = desk.api.get("/v1/journal/entries")
    assert (response.status_code, code_of(response.json())) == (500, "storage_unavailable")
    assert "SECRET" not in response.text


# ── Collection for research ────────────────────────────────────────────────────


def test_collection_takes_every_settled_consented_booking_and_nothing_else(desk: Desk) -> None:
    known = desk.contribute()["entry_id"]
    desk.contribute(journey={"train_number": "12302"})  # outcome never arrives
    desk.contribute(journey={"train_number": "12303", "journey_date": "2026-12-20"})
    private = desk.enrol(journey={"train_number": "12304"})["entry_id"]
    desk.clock.at(JOURNEY_DATE)
    desk.outcome(known, "CNF", "RAC 4")
    desk.outcome(private, "CNF", "CNF")
    assert desk.collect()["collected"] == 0  # the day of travel is not over

    desk.clock.at(JOURNEY_DATE + timedelta(days=3))
    assert desk.collect() == {"batch_id": JOURNAL_BATCH_ID, "collected": 1, "without_outcome": 0}
    desk.clock.at(JOURNEY_DATE + timedelta(days=8))
    assert desk.collect() == {"batch_id": JOURNAL_BATCH_ID, "collected": 1, "without_outcome": 1}
    assert desk.collect()["collected"] == 0

    cohort = desk.cohort()
    assert [s.train_number for s in cohort.submissions] == ["12301", "12302"]
    assert {s.review_status for s in cohort.submissions} == {ReviewStatus.PENDING_REVIEW}
    labels = [p.outcome for s in cohort.submissions for p in s.passengers]
    assert LabelConfidence.VERIFIED not in {o.label_confidence for o in labels}
    assert [o.censoring_reason.value for o in labels[2:]] == ["outcome_missing"] * 2
    text = desk.operator.workspace.get_batch_path(JOURNAL_BATCH_ID).read_text(encoding="utf-8")
    assert known not in text  # the file does not carry the journal's own id
    assert desk.operator.get_status()["is_synthetic_environment"] is False


def test_a_collected_booking_is_locked_but_can_still_be_withdrawn(desk: Desk) -> None:
    entry_id = desk.contribute()["entry_id"]
    desk.clock.at(JOURNEY_DATE)
    desk.outcome(entry_id, "CNF", "CNF")
    desk.clock.at(JOURNEY_DATE + timedelta(days=1))
    desk.collect()
    assert code_of(desk.outcome(entry_id, "RAC 1", "RAC 2", expect=409)) == "ALREADY_COLLECTED"

    entry = desk.api.get(f"/v1/journal/entries/{entry_id}").json()
    submission_id = entry["contribution"]["submission_id"]
    desk.operator.review_submission(
        JOURNAL_BATCH_ID,
        submission_id=submission_id,
        action="approved",
        reviewer="reviewer",
        rationale="Checked by the test",
    )
    desk.operator.execute_export(JOURNAL_BATCH_ID)
    export = desk.operator.workspace.get_export_path(JOURNAL_BATCH_ID)
    assert len(load_longitudinal_dataset(export).booking_groups) == 1

    url = f"/v1/journal/entries/{entry_id}"
    assert desk.api.delete(f"{url}/contribution").json()["cohort_record"] == "withdrawn"
    assert desk.api.get(url).json()["contribution"]["state"] == "withdrawn"
    assert desk.cohort().submissions[0].is_erased
    cohort_file = desk.operator.workspace.get_batch_path(JOURNAL_BATCH_ID)
    assert "12301" not in cohort_file.read_text(encoding="utf-8")
    assert load_longitudinal_dataset(export).booking_groups == []

    assert desk.api.delete(url).json()["cohort_record"] == "already_withdrawn"
    assert len(desk.cohort().withdrawal_log) == 1


def test_an_unreadable_cohort_keeps_the_entry_so_the_withdrawal_can_be_retried(desk: Desk) -> None:
    entry_id = desk.contribute()["entry_id"]
    desk.clock.at(JOURNEY_DATE + timedelta(days=8))
    desk.collect()
    path = desk.operator.workspace.get_batch_path(JOURNAL_BATCH_ID)
    intact = path.read_text(encoding="utf-8")
    path.write_text("{", encoding="utf-8")
    refused = desk.api.delete(f"/v1/journal/entries/{entry_id}")
    assert (refused.status_code, code_of(refused.json())) == (409, "COHORT_UNAVAILABLE")
    path.write_text(intact, encoding="utf-8")
    deleted = desk.api.delete(f"/v1/journal/entries/{entry_id}")
    assert deleted.json()["cohort_record"] == "withdrawn"


def test_a_cohort_file_that_was_removed_has_nothing_to_withdraw(desk: Desk) -> None:
    entry_id = desk.contribute()["entry_id"]
    desk.clock.at(JOURNEY_DATE + timedelta(days=8))
    desk.collect()
    desk.operator.workspace.get_batch_path(JOURNAL_BATCH_ID).unlink()
    deleted = desk.api.delete(f"/v1/journal/entries/{entry_id}")
    assert deleted.json()["cohort_record"] == "not_found"


def test_withdrawing_before_collection_leaves_a_count_and_no_submission(desk: Desk) -> None:
    entry_id = desk.contribute()["entry_id"]
    url = f"/v1/journal/entries/{entry_id}/contribution"
    assert desk.api.delete(url).json()["cohort_record"] == "none"
    assert desk.api.delete(url).json()["cohort_record"] == "none"
    assert desk.journal.store.counter(LEFT_BEFORE_COLLECTION) == 1
    desk.clock.at(JOURNEY_DATE + timedelta(days=8))
    assert desk.collect()["collected"] == 0


def test_a_repeat_after_an_interrupted_collection_adds_no_duplicate(desk: Desk) -> None:
    desk.contribute()
    desk.clock.at(JOURNEY_DATE + timedelta(days=8))
    before = desk.journal.entries()[0]
    desk.collect()
    desk.journal.store.put(before)  # as if the journal commit had been lost
    desk.collect()
    assert len(desk.cohort().submissions) == 1
    assert desk.journal.entries()[0].contribution.submission_id is not None


def _collect_and_lose_the_commit(desk: Desk, monkeypatch: pytest.MonkeyPatch) -> None:
    """Stop the way a killed process would: the cohort file is written, the journal is not."""
    put = desk.journal.store.put

    def interrupted(entry) -> None:
        if entry.contribution.state is ContributionState.SUBMITTED:
            raise KeyboardInterrupt
        put(entry)

    with monkeypatch.context() as patch:
        patch.setattr(desk.journal.store, "put", interrupted)
        with pytest.raises(KeyboardInterrupt):
            desk.journal.collect(salt=SALT)


def test_a_withdrawal_after_an_interrupted_collection_reaches_the_cohort(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry_id = desk.contribute()["entry_id"]
    desk.clock.at(JOURNEY_DATE + timedelta(days=8))
    _collect_and_lose_the_commit(desk, monkeypatch)
    assert len(desk.cohort().submissions) == 1

    withdrawn = desk.api.delete(f"/v1/journal/entries/{entry_id}").json()
    assert withdrawn["cohort_record"] == "withdrawn"
    assert desk.cohort().submissions[0].consent.withdrawn is True


def test_an_interrupted_collection_finishes_even_if_the_salt_changed(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk.contribute()
    desk.clock.at(JOURNEY_DATE + timedelta(days=8))
    _collect_and_lose_the_commit(desk, monkeypatch)
    desk.journal.collect(salt=SALT[::-1])
    assert len(desk.cohort().submissions) == 1
    assert desk.journal.entries()[0].contribution.state is ContributionState.SUBMITTED


def test_collection_needs_a_salt(desk: Desk, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RAILCONFIRM_PSEUDONYM_SALT")
    assert code_of(desk.collect(expect=409)) == "PSEUDONYM_SALT_REQUIRED"


def test_a_demonstration_never_reaches_the_cohort(tmp_path: Path) -> None:
    demo = Desk(tmp_path, reviewed_by="maintainer", demonstration=True)
    body = demo.enrol(expect=409, contribute=True, notice_version=CONSENT_NOTICE_VERSION)
    assert code_of(body) == "CONTRIBUTION_UNAVAILABLE"
    assert demo.enrol()["is_demonstration"] is True
    demo.clock.at(JOURNEY_DATE + timedelta(days=8))
    assert code_of(demo.collect(expect=409)) == "COLLECTION_BLOCKED"


def test_a_tracked_booking_becomes_a_valid_training_row(desk: Desk) -> None:
    """The whole path: journal, review, export, as-of snapshot, dataset validator."""
    entry_id = desk.contribute()["entry_id"]
    seen = desk.clock.at(date(2026, 11, 13))
    desk.api.post(
        f"/v1/journal/entries/{entry_id}/observations",
        json={"statuses": ["RAC 1", "GNWL/2"], "observed_at": seen.isoformat()},
    )
    desk.clock.at(JOURNEY_DATE)
    desk.outcome(entry_id, "CNF", "RAC 4")
    desk.clock.at(JOURNEY_DATE + timedelta(days=1))
    desk.collect()
    desk.operator.review_submission(
        JOURNAL_BATCH_ID,
        submission_id=desk.cohort().submissions[0].submission_id,
        action="approved",
        reviewer="reviewer",
        rationale="Checked by the test",
    )
    desk.operator.execute_export(JOURNAL_BATCH_ID)
    dataset = load_longitudinal_dataset(desk.operator.workspace.get_export_path(JOURNAL_BATCH_ID))

    week_before = create_point_in_time_snapshot(dataset, as_of_lead_days=7).frame
    day_before = create_point_in_time_snapshot(dataset, as_of_lead_days=1).frame
    assert list(week_before["current_status"]) == ["GNWL/12", "GNWL/13"]
    assert list(day_before["current_status"]) == ["RAC 1", "GNWL/2"]
    assert list(day_before["final_chart_status"]) == ["CNF", "RAC 4"]
    assert validate_dataset(day_before).valid_rows == 2


def test_the_frozen_estimate_is_the_engines_own(tmp_path: Path) -> None:
    from railconfirm.demo.build import build_demo

    build_demo(tmp_path / "demo", journey_dates=40, bookings_per_date=40)
    from railconfirm.inference.registry import ModelRegistry

    engine = InferenceEngine(
        registry=ModelRegistry(
            models_dir=tmp_path / "demo" / "models", active_version="demo_v1", demo_mode=True
        )
    )
    desk = Desk(tmp_path, reviewed_by=None, demonstration=True)
    desk.app.state.engine = engine
    entry = desk.enrol()
    assert entry["model_version"] == "demo_v1"
    assert 0 < entry["passengers"][0]["p_target_event"] < 1
