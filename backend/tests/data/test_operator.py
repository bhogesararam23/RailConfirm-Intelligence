"""Unit and integration tests for the local operator service layer (ADR-0050/0051)."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from railconfirm.data.operator import (
    OperatorService,
    OperatorWorkspace,
)
from railconfirm.data.prospective import (
    ProspectiveBatch,
    ReviewStatus,
    validate_prospective_batch,
)
from railconfirm.domain.exceptions import DatasetValidationError, SecurityError


def test_operator_workspace_initialization_and_listing(tmp_path: Path) -> None:
    ws_dir = tmp_path / "operator_workspace"
    ws = OperatorWorkspace(ws_dir)
    ws.initialize()

    assert ws.batches_dir.is_dir()
    assert ws.exports_dir.is_dir()
    assert ws.quarantine_dir.is_dir()
    assert ws.rehearsals_dir.is_dir()
    assert ws.list_batch_files() == []


def test_operator_service_lifecycle_seed_inspect_review_withdraw_export_reconcile(
    tmp_path: Path,
) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")

    # 1. Status initially empty
    status = service.get_status()
    assert status["operator_enabled"] is True
    assert status["batches_count"] == 0
    assert status["is_synthetic_environment"] is True

    # 2. Seed synthetic fixture
    summary = service.seed_synthetic_fixture("BATCH_OP_001")
    assert summary.batch_id == "BATCH_OP_001"
    assert summary.total_submissions == 8
    assert summary.pending_count > 0

    # 3. List batches
    batches = service.list_batches()
    assert len(batches) == 1
    assert batches[0].batch_id == "BATCH_OP_001"

    # 4. Inspect batch
    inspection = service.inspect_batch("BATCH_OP_001")
    assert inspection.summary.batch_id == "BATCH_OP_001"
    assert inspection.pii_scan["passed"] is True
    assert inspection.pii_scan["findings_count"] == 0
    assert inspection.audit_report["total_submissions"] == 8
    assert len(inspection.submissions) == 8

    # 5. Review submission
    sub_id = inspection.submissions[0]["submission_id"]
    rev_result = service.review_submission(
        "BATCH_OP_001",
        submission_id=sub_id,
        action="approved",
        reviewer="lead_operator",
        rationale="Synthetic submission verified and approved for pilot simulation.",
    )
    assert rev_result.action == "approved"
    assert rev_result.reviewer == "lead_operator"
    assert rev_result.batch_summary.approved_count == 1

    # Also approve second submission
    sub_id_2 = inspection.submissions[1]["submission_id"]
    service.review_submission(
        "BATCH_OP_001",
        submission_id=sub_id_2,
        action="approved",
        reviewer="lead_operator",
        rationale="Synthetic submission approved.",
    )

    # 6. Preview export
    preview = service.preview_export("BATCH_OP_001")
    assert preview.batch_id == "BATCH_OP_001"
    assert preview.approved_count == 2
    assert preview.excluded_count == 6
    assert preview.booking_groups_count == 2

    # 7. Execute export
    export_res = service.execute_export("BATCH_OP_001")
    assert export_res.booking_groups_count == 2
    assert export_res.lineage_status == "verified_in_sync"
    assert Path(export_res.export_path).is_file()

    # 8. Inspect lineage (should be in sync)
    lineage = service.inspect_lineage("BATCH_OP_001")
    assert lineage.is_synced is True
    assert lineage.status == "verified_in_sync"
    assert lineage.source_sha256_matches is True
    assert lineage.withdrawn_groups_present == []

    # 9. Withdraw an approved submission (simulating post-export participant withdrawal)
    erased = next(
        s
        for s in ProspectiveBatch.load(service.workspace.get_batch_path("BATCH_OP_001")).submissions
        if s.submission_id == sub_id
    )
    withdrawn = service.withdraw_submission(
        "BATCH_OP_001",
        submission_id=sub_id,
        reason="Participant requested deletion of ticket observations.",
        operator="lead_operator",
    )
    assert withdrawn.submission_id == sub_id
    assert withdrawn.audit_record["reason"] == "Participant requested deletion of ticket observations."

    # 10. The export was regenerated without the booking, and no file still holds it
    lineage = service.inspect_lineage("BATCH_OP_001")
    assert lineage.is_synced is True
    batch_text = service.workspace.get_batch_path("BATCH_OP_001").read_text(encoding="utf-8")
    export_text = Path(export_res.export_path).read_text(encoding="utf-8")
    assert erased.passengers[0].observations[0].observation_id not in batch_text + export_text
    assert erased.pseudonym_group_id not in export_text

    # 11. A later rejection still makes the export stale, and reconciling repairs it
    remaining = next(
        s
        for s in ProspectiveBatch.load(service.workspace.get_batch_path("BATCH_OP_001")).submissions
        if s.review_status is ReviewStatus.APPROVED
    )
    service.review_submission(
        "BATCH_OP_001",
        submission_id=remaining.submission_id,
        action="rejected",
        reviewer="lead_operator",
        rationale="Rejected after export.",
    )
    stale = service.inspect_lineage("BATCH_OP_001")
    assert stale.status == "stale_unapproved_records_present"
    reconcile_res = service.reconcile_export("BATCH_OP_001")
    assert reconcile_res.reconciled_booking_groups == 0
    assert reconcile_res.lineage.is_synced is True
    assert reconcile_res.lineage.status == "verified_in_sync"
    assert reconcile_res.lineage.withdrawn_groups_present == []


def test_a_withdrawal_stands_when_the_export_cannot_be_regenerated(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_BAD_EXPORT")
    path = service.workspace.get_batch_path("BATCH_BAD_EXPORT")
    sub_id = ProspectiveBatch.load(path).submissions[0].submission_id
    service.execute_export("BATCH_BAD_EXPORT")
    export = service.workspace.get_export_path("BATCH_BAD_EXPORT")
    export.write_text("{", encoding="utf-8")

    with pytest.raises(DatasetValidationError, match="may still contain it"):
        service.withdraw_submission(
            "BATCH_BAD_EXPORT", submission_id=sub_id, reason="Asked to leave.", operator="lead"
        )
    assert ProspectiveBatch.load(path).submissions[0].is_erased


def test_operator_service_review_validations(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_VAL_001")

    # Reject non-existent batch
    with pytest.raises(DatasetValidationError) as exc_info:
        service.review_submission(
            "NON_EXISTENT",
            submission_id="SUB_001",
            action="approved",
            reviewer="op",
            rationale="rationale",
        )
    assert "not found" in str(exc_info.value)

    # Reject non-existent submission
    with pytest.raises(DatasetValidationError) as exc_info:
        service.review_submission(
            "BATCH_VAL_001",
            submission_id="SUB_DOES_NOT_EXIST",
            action="approved",
            reviewer="op",
            rationale="rationale",
        )
    assert "not found" in str(exc_info.value)

    # Reject empty reviewer
    with pytest.raises(DatasetValidationError) as exc_info:
        service.review_submission(
            "BATCH_VAL_001",
            submission_id="SUB_REH_001",
            action="approved",
            reviewer="   ",
            rationale="rationale",
        )
    assert "Reviewer identifier is required" in str(exc_info.value)

    # Reject empty rationale
    with pytest.raises(DatasetValidationError) as exc_info:
        service.review_submission(
            "BATCH_VAL_001",
            submission_id="SUB_REH_001",
            action="approved",
            reviewer="op",
            rationale="   ",
        )
    assert "Review rationale is required" in str(exc_info.value)

    # Reject invalid action
    with pytest.raises(DatasetValidationError) as exc_info:
        service.review_submission(
            "BATCH_VAL_001",
            submission_id="SUB_REH_001",
            action="invalid_action_name",
            reviewer="op",
            rationale="rationale",
        )
    assert "Invalid review action" in str(exc_info.value)


def test_operator_service_refuses_approval_of_personal_data(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_PII_001")

    # Attempting to approve with personal data in rationale must raise SecurityError
    with pytest.raises(SecurityError) as exc_info:
        service.review_submission(
            "BATCH_PII_001",
            submission_id="SUB_REH_001",
            action="approved",
            reviewer="op",
            rationale="Passenger email is test.passenger@example.com for follow up.",
        )
    assert "personal data detected" in str(exc_info.value)


def test_operator_service_withdrawal_validations(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_WITHDRAW_VAL")

    # Empty operator
    with pytest.raises(DatasetValidationError) as exc_info:
        service.withdraw_submission(
            "BATCH_WITHDRAW_VAL",
            submission_id="SUB_REH_001",
            reason="valid reason",
            operator="",
        )
    assert "Operator identifier is required" in str(exc_info.value)

    # Empty reason
    with pytest.raises(DatasetValidationError) as exc_info:
        service.withdraw_submission(
            "BATCH_WITHDRAW_VAL",
            submission_id="SUB_REH_001",
            reason="   ",
            operator="op",
        )
    assert "Withdrawal reason is required" in str(exc_info.value)


def test_operator_service_rehearsal_run_and_retrieve(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")

    assert service.get_latest_rehearsal() is None

    report = service.run_rehearsal()
    assert report.software_rehearsal_passed is True

    latest = service.get_latest_rehearsal()
    assert latest is not None
    assert latest["software_rehearsal_passed"] is True
    assert latest["gate_count"] == 15


# ── ADR-0051 hardening regressions ─────────────────────────────────────────────


def _force_symlink(link: Path, target: Path) -> None:
    """Create a symlink, skipping the test where the platform forbids it."""
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError) as exc:  # pragma: no cover - platform dependent
        pytest.skip(f"Symbolic links are unavailable on this platform: {exc}")


def test_repeated_seed_refuses_and_preserves_review_history(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_DUP_001")
    inspection = service.inspect_batch("BATCH_DUP_001")
    service.review_submission(
        "BATCH_DUP_001",
        submission_id=inspection.submissions[0]["submission_id"],
        action="approved",
        reviewer="op",
        rationale="Approved a single synthetic record.",
    )

    with pytest.raises(DatasetValidationError) as exc_info:
        service.seed_synthetic_fixture("BATCH_DUP_001")
    assert "already exists" in str(exc_info.value)

    # The first batch's review history must survive the refused re-seed.
    after = service.inspect_batch("BATCH_DUP_001")
    assert after.summary.approved_count == 1
    assert after.summary.total_submissions == 8


def test_seed_allow_existing_only_on_explicit_reset(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_RESET_001")
    inspection = service.inspect_batch("BATCH_RESET_001")
    service.review_submission(
        "BATCH_RESET_001",
        submission_id=inspection.submissions[0]["submission_id"],
        action="approved",
        reviewer="op",
        rationale="Approved before reset.",
    )

    reset = service.seed_synthetic_fixture("BATCH_RESET_001", allow_existing=True)
    assert reset.approved_count == 0
    assert reset.pending_count == 8


@pytest.mark.parametrize(
    "bad_id",
    ["../escape", "..\\escape", "sub/dir", "a:b", ".hidden", "..", "", "   ", "x\x00y"],
)
def test_seed_rejects_unsafe_identifiers(tmp_path: Path, bad_id: str) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    with pytest.raises(DatasetValidationError):
        service.seed_synthetic_fixture(bad_id)
    # No file may have been written for a rejected identifier.
    assert service.workspace.list_batch_files() == []


@pytest.mark.parametrize("bad_id", ["../escape", "..\\escape", "a/b", ".hidden", ".."])
def test_workspace_path_resolution_rejects_traversal(tmp_path: Path, bad_id: str) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    with pytest.raises(DatasetValidationError):
        service.workspace.get_batch_path(bad_id)
    with pytest.raises(DatasetValidationError):
        service.workspace.get_export_path(bad_id)


def test_seed_refuses_symlink_that_escapes_workspace(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    outside = tmp_path / "outside_batch.json"
    outside.write_text("{}", encoding="utf-8")
    _force_symlink(service.workspace.batches_dir / "BATCH_LINK.json", outside)

    with pytest.raises(DatasetValidationError):
        service.seed_synthetic_fixture("BATCH_LINK")
    # The link target outside the workspace must not have been written.
    assert outside.read_text(encoding="utf-8") == "{}"


def test_export_refuses_symlink_that_escapes_workspace(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_EXP_LINK")
    inspection = service.inspect_batch("BATCH_EXP_LINK")
    service.review_submission(
        "BATCH_EXP_LINK",
        submission_id=inspection.submissions[0]["submission_id"],
        action="approved",
        reviewer="op",
        rationale="Approved for the export path test.",
    )
    outside = tmp_path / "outside_export.json"
    outside.write_text("{}", encoding="utf-8")
    _force_symlink(service.workspace.exports_dir / "export_BATCH_EXP_LINK.json", outside)

    with pytest.raises(DatasetValidationError):
        service.execute_export("BATCH_EXP_LINK")
    assert outside.read_text(encoding="utf-8") == "{}"


@pytest.mark.parametrize("action", ["approved", "rejected", "quarantined"])
def test_review_scans_rationale_for_every_action(tmp_path: Path, action: str) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_PII_ACTION")
    with pytest.raises(SecurityError):
        service.review_submission(
            "BATCH_PII_ACTION",
            submission_id="SUB_REH_001",
            action=action,
            reviewer="operator",
            rationale="Passenger contact is leak@example.com.",
        )


def test_review_scans_reviewer_identifier(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_PII_REVIEWER")
    with pytest.raises(SecurityError):
        service.review_submission(
            "BATCH_PII_REVIEWER",
            submission_id="SUB_REH_001",
            action="approved",
            reviewer="operator@example.com",
            rationale="Clean rationale text.",
        )


@pytest.mark.parametrize(
    ("reason", "operator"),
    [
        ("Passenger phone 9876543210 must be removed.", "operator"),
        ("Ordinary withdrawal reason.", "operator@example.com"),
    ],
)
def test_withdraw_scans_reason_and_operator(tmp_path: Path, reason: str, operator: str) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_PII_WITHDRAW")
    with pytest.raises(SecurityError):
        service.withdraw_submission(
            "BATCH_PII_WITHDRAW",
            submission_id="SUB_REH_001",
            reason=reason,
            operator=operator,
        )


def test_export_and_preview_cannot_bypass_pii_gate(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_PII_EXPORT")

    # Inject personal data directly into the persisted batch, simulating a file
    # that reached the workspace outside the review flow. Calling export directly
    # must still be refused, so a direct export is not a privacy bypass.
    path = service.workspace.get_batch_path("BATCH_PII_EXPORT")
    batch = ProspectiveBatch.load(path)
    batch.submissions[0].review_status = ReviewStatus.APPROVED
    batch.submissions[0].review_notes = "Participant email on file: leak@example.com"
    batch.save(path)

    inspection = service.inspect_batch("BATCH_PII_EXPORT")
    assert inspection.pii_scan["passed"] is False
    assert inspection.pii_scan["findings_count"] >= 1

    with pytest.raises(SecurityError):
        service.preview_export("BATCH_PII_EXPORT")
    with pytest.raises(SecurityError):
        service.execute_export("BATCH_PII_EXPORT")


@pytest.mark.parametrize("payload", ['{"batch_id": "X", ', "not json at all", ""])
def test_corrupt_batch_is_surfaced_not_hidden(tmp_path: Path, payload: str) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_GOOD")
    (service.workspace.batches_dir / "BATCH_CORRUPT.json").write_text(payload, encoding="utf-8")

    summaries = {s.batch_id: s for s in service.list_batches()}
    assert summaries["BATCH_CORRUPT"].error is not None
    assert summaries["BATCH_GOOD"].error is None

    status = service.get_status()
    assert status["batches_count"] == 2
    assert status["unreadable_batches_count"] == 1

    with pytest.raises(DatasetValidationError):
        service.inspect_batch("BATCH_CORRUPT")


def test_review_write_failure_preserves_existing_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_ATOMIC")
    path = service.workspace.get_batch_path("BATCH_ATOMIC")
    before = path.read_text(encoding="utf-8")
    inspection = service.inspect_batch("BATCH_ATOMIC")

    def failing_fsync(fd: int) -> None:
        raise OSError("simulated disk failure during write")

    monkeypatch.setattr(os, "fsync", failing_fsync)
    with pytest.raises(OSError):
        service.review_submission(
            "BATCH_ATOMIC",
            submission_id=inspection.submissions[0]["submission_id"],
            action="approved",
            reviewer="op",
            rationale="Rationale that must never be persisted.",
        )
    monkeypatch.undo()

    # The interrupted write leaves the original batch intact and no temp file.
    assert path.read_text(encoding="utf-8") == before
    assert list(service.workspace.batches_dir.glob(".tmp_*")) == []
    assert service.inspect_batch("BATCH_ATOMIC").summary.approved_count == 0


def test_concurrent_reviews_do_not_lose_updates(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_CONCURRENT")
    inspection = service.inspect_batch("BATCH_CONCURRENT")
    sub_ids = [s["submission_id"] for s in inspection.submissions]
    assert len(sub_ids) == 8

    def approve(sub_id: str) -> None:
        service.review_submission(
            "BATCH_CONCURRENT",
            submission_id=sub_id,
            action="approved",
            reviewer="op",
            rationale="Concurrent approval of a synthetic record.",
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        for future in [pool.submit(approve, sid) for sid in sub_ids]:
            future.result()

    # Every approval must be present; none may be dropped by a lost update.
    assert service.inspect_batch("BATCH_CONCURRENT").summary.approved_count == 8


def test_concurrent_review_and_withdrawal_are_consistent(tmp_path: Path) -> None:
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_CONCURRENT_MIX")
    inspection = service.inspect_batch("BATCH_CONCURRENT_MIX")
    sub_ids = [s["submission_id"] for s in inspection.submissions]

    def approve(sub_id: str) -> None:
        service.review_submission(
            "BATCH_CONCURRENT_MIX",
            submission_id=sub_id,
            action="approved",
            reviewer="op",
            rationale="Concurrent approval.",
        )

    def withdraw(sub_id: str) -> None:
        service.withdraw_submission(
            "BATCH_CONCURRENT_MIX",
            submission_id=sub_id,
            reason="Concurrent consent withdrawal.",
            operator="op",
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(approve, sid) for sid in sub_ids[:4]]
        futures += [pool.submit(withdraw, sid) for sid in sub_ids[4:]]
        for future in futures:
            future.result()

    summary = service.inspect_batch("BATCH_CONCURRENT_MIX").summary
    assert summary.approved_count == 4
    assert summary.withdrawn_count == 4


def test_review_submission_cannot_supersede_a_withdrawal(tmp_path: Path) -> None:
    """The operator service inherits the terminal-withdrawal invariant.

    Regression: ``review_submission`` delegated every action to ``review_batch``,
    whose guards covered only approval, so an operator could reject or quarantine a
    participant's withdrawn submission and desynchronise the review-status counts
    from the withdrawal accounting the workbench displays.
    """
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_WITHDRAWN_REVIEW")
    inspection = service.inspect_batch("BATCH_WITHDRAWN_REVIEW")
    sub_id = inspection.submissions[0]["submission_id"]

    service.withdraw_submission(
        "BATCH_WITHDRAWN_REVIEW",
        submission_id=sub_id,
        reason="Participant withdrew consent.",
        operator="privacy_officer",
    )

    for action in ("rejected", "quarantined", "pending_review"):
        with pytest.raises(SecurityError, match="participant consent was withdrawn"):
            service.review_submission(
                "BATCH_WITHDRAWN_REVIEW",
                submission_id=sub_id,
                action=action,
                reviewer="operator_alpha",
                rationale="Attempting to supersede the withdrawal.",
            )

    after = service.inspect_batch("BATCH_WITHDRAWN_REVIEW")
    target = next(s for s in after.submissions if s["submission_id"] == sub_id)
    assert target["review_status"] == "withdrawn"
    assert after.summary.withdrawn_count == 1
    assert after.summary.rejected_count == 0
    assert after.summary.quarantined_count == 0
    assert len(after.withdrawal_log) == 1

    # The persisted governance audit agrees with the workbench summary.
    persisted = ProspectiveBatch.load(Path(after.summary.file_path))
    report = validate_prospective_batch(persisted)
    assert report.review_status_counts["withdrawn"] == 1
    assert report.review_status_counts["rejected"] == 0
    assert report.withdrawn_submissions == 1


def test_review_submission_refuses_the_withdrawn_action(tmp_path: Path) -> None:
    """Withdrawal has one route: ``withdraw_submission``, with its audit record.

    Regression: ``review_submission(action="withdrawn")`` marked the review status
    WITHDRAWN without setting ``consent.withdrawn`` or writing a
    ``WithdrawalAuditRecord``, so the workbench could report a withdrawn submission
    with an empty withdrawal log.
    """
    service = OperatorService.from_directory(tmp_path / "op_ws")
    service.seed_synthetic_fixture("BATCH_WITHDRAWN_ACTION")
    inspection = service.inspect_batch("BATCH_WITHDRAWN_ACTION")
    sub_id = inspection.submissions[0]["submission_id"]

    with pytest.raises(DatasetValidationError, match="not a review action"):
        service.review_submission(
            "BATCH_WITHDRAWN_ACTION",
            submission_id=sub_id,
            action="withdrawn",
            reviewer="operator_alpha",
            rationale="Withdrawing through the review endpoint.",
        )

    after = service.inspect_batch("BATCH_WITHDRAWN_ACTION")
    target = next(s for s in after.submissions if s["submission_id"] == sub_id)
    assert target["review_status"] == "pending_review"
    assert after.summary.withdrawn_count == 0
    assert after.withdrawal_log == []

    # The dedicated withdrawal route still works and records the audit evidence.
    result = service.withdraw_submission(
        "BATCH_WITHDRAWN_ACTION",
        submission_id=sub_id,
        reason="Participant withdrew consent.",
        operator="privacy_officer",
    )
    assert result.submission_id == sub_id
    recorded = service.inspect_batch("BATCH_WITHDRAWN_ACTION")
    assert recorded.summary.withdrawn_count == 1
    assert len(recorded.withdrawal_log) == 1
    assert recorded.withdrawal_log[0]["submission_id"] == sub_id
