"""Local operator service layer for prospective data lifecycle management.

This module provides a typed, local-only service interface for inspecting,
reviewing, withdrawing, exporting, and reconciling prospective batches and
running lifecycle rehearsals. It orchestrates the existing domain and data
primitives without duplicating their business rules.

Guarantees:
- Local-first & offline: no external network calls or third-party providers.
- Privacy-preserving: no raw PNRs, names, phone numbers or credentials.
- Fail-closed: strict validation of actions, reviewers, and rationales.
- Atomic I/O: updates are written crash-safely.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from railconfirm.data.longitudinal import (
    load_longitudinal_dataset,
)
from railconfirm.data.prospective import (
    ProspectiveBatch,
    ProspectiveSubmission,
    ReviewStatus,
    compute_canonical_batch_sha256,
    export_batch_to_longitudinal,
    intake_prospective_submission,
    mask_sensitive_token,
    reconcile_and_regenerate_export,
    review_batch,
    scan_for_personal_data,
    validate_prospective_batch,
    verify_export_lineage,
    withdraw_submission,
)
from railconfirm.data.rehearsal import (
    DEFAULT_REHEARSAL_SALT,
    RehearsalReport,
    build_primary_batch,
    run_prospective_rehearsal,
)
from railconfirm.domain.exceptions import DatasetValidationError, SecurityError

# ── Workspace path safety ─────────────────────────────────────────────────────

# Characters that could turn a batch or export identifier into a path that
# escapes its directory (separators, parent references, drive/ADS colons, NUL).
JOURNAL_BATCH_ID = "JOURNAL_COHORT"
"""The one batch that holds bookings contributed through the outcome journal (ADR-0054).

It is the only batch in the workspace that can hold real participants, so its presence is
what stops the workbench describing itself as synthetic."""

_UNSAFE_IDENTIFIER_TOKENS: tuple[str, ...] = ("/", "\\", "\x00", ":")

# Serializes read-modify-write of a batch file within this process, so two
# concurrent review/withdrawal requests cannot both read the same version and
# each write back a result that drops the other's change (a lost update). The
# operator workbench is a single local process; cross-process coordination is a
# documented non-goal (see ADR-0051).
_LOCK_REGISTRY: dict[str, threading.RLock] = {}
_LOCK_REGISTRY_GUARD = threading.Lock()


def _path_lock(key: str) -> threading.RLock:
    """Return the process-wide re-entrant lock guarding a given filesystem path."""
    with _LOCK_REGISTRY_GUARD:
        lock = _LOCK_REGISTRY.get(key)
        if lock is None:
            lock = threading.RLock()
            _LOCK_REGISTRY[key] = lock
        return lock


def _validate_identifier(value: str, *, label: str) -> str:
    """Validate a user-supplied batch or submission identifier.

    An identifier is a single opaque token, never a path. Rejecting separators,
    parent references, leading dots and reserved characters means it can never be
    used to reach outside the workspace.
    """
    clean = value.strip()
    if not clean:
        raise DatasetValidationError(f"{label} must not be empty.")
    if clean in {".", ".."} or clean.startswith("."):
        raise DatasetValidationError(f"{label} must not begin with '.'.")
    if any(token in clean for token in _UNSAFE_IDENTIFIER_TOKENS):
        # The supplied value is redacted so a malformed identifier that happens to
        # carry an email or PNR is not echoed back into the response or the log.
        raise DatasetValidationError(
            f"{label} '{mask_sensitive_token(value)}' must not contain path separators "
            "or reserved characters."
        )
    return clean


def _confined_path(base_dir: Path, filename: str, *, label: str) -> Path:
    """Resolve ``base_dir / filename`` and refuse anything that leaves ``base_dir``."""
    base = base_dir.resolve()
    base.mkdir(parents=True, exist_ok=True)
    candidate = (base / filename).resolve()
    if candidate.parent != base:
        raise DatasetValidationError(
            f"{label} resolves outside the operator workspace directory."
        )
    return candidate


def _refuse_symlink(path: Path, *, label: str) -> None:
    """Refuse to write through a symbolic link at ``path``.

    A symlink whose name matches an expected artifact could otherwise redirect a
    write to an arbitrary file elsewhere on the machine.
    """
    if path.is_symlink():
        raise DatasetValidationError(
            f"Refusing to write {label}: '{path.name}' is a symbolic link, "
            "which could redirect the write outside the workspace."
        )


def scan_batch_text_fields(batch: ProspectiveBatch) -> list[str]:
    """Scan every operator-supplied text and identifier field in a batch for PII.

    Covers review notes, reviewer identifiers, withdrawal reasons, withdrawal
    operators and consent withdrawal reasons — not only ``review_notes`` — so a
    finding cannot be hidden by which lifecycle field it was written into. The
    scan is the same heuristic regex filter used elsewhere; it is a technical
    safeguard, not a legal guarantee of zero personal data.
    """
    return scan_for_personal_data(batch.to_dict(), path="batch")


@dataclass
class BatchSummary:
    """High-level summary of a prospective batch.

    ``error`` is set only when a batch file exists in the workspace but cannot be
    read or parsed. Such a batch is surfaced rather than silently dropped, so a
    corrupt or partially written file stays visible in the dashboard instead of
    disappearing. It carries a safe, non-identifying message; the raw file content
    and any field values are never echoed.
    """

    batch_id: str
    file_path: str
    schema_version: str
    created_at: str
    total_submissions: int
    approved_count: int
    rejected_count: int
    quarantined_count: int
    pending_count: int
    withdrawn_count: int
    canonical_sha256: str
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BatchInspectionResult:
    """Detailed inspection of a prospective batch with governance and PII audit."""

    summary: BatchSummary
    pii_scan: dict[str, Any]
    audit_report: dict[str, Any]
    submissions: list[dict[str, Any]]
    withdrawal_log: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary.to_dict(),
            "pii_scan": self.pii_scan,
            "audit_report": self.audit_report,
            "submissions": self.submissions,
            "withdrawal_log": self.withdrawal_log,
        }


@dataclass
class ReviewSubmissionResult:
    """Result of reviewing a prospective submission."""

    submission_id: str
    action: str
    reviewer: str
    reviewed_at: str
    rationale: str
    batch_sha256: str
    batch_summary: BatchSummary

    def to_dict(self) -> dict[str, Any]:
        return {
            "submission_id": self.submission_id,
            "action": self.action,
            "reviewer": self.reviewer,
            "reviewed_at": self.reviewed_at,
            "rationale": self.rationale,
            "batch_sha256": self.batch_sha256,
            "batch_summary": self.batch_summary.to_dict(),
        }


@dataclass
class WithdrawSubmissionResult:
    """Result of withdrawing a prospective submission."""

    submission_id: str
    operator: str
    reason: str
    withdrawn_at: str
    batch_sha256: str
    audit_record: dict[str, Any]
    batch_summary: BatchSummary

    def to_dict(self) -> dict[str, Any]:
        return {
            "submission_id": self.submission_id,
            "operator": self.operator,
            "reason": self.reason,
            "withdrawn_at": self.withdrawn_at,
            "batch_sha256": self.batch_sha256,
            "audit_record": self.audit_record,
            "batch_summary": self.batch_summary.to_dict(),
        }


@dataclass
class ExportPreviewResult:
    """Preview of longitudinal export before persistence."""

    batch_id: str
    total_considered: int
    approved_count: int
    excluded_count: int
    booking_groups_count: int
    passenger_reservations_count: int
    preview_booking_groups: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExportExecutionResult:
    """Result of executing an export to longitudinal dataset."""

    batch_id: str
    dataset_id: str
    export_path: str
    source_batch_sha256: str
    booking_groups_count: int
    passenger_reservations_count: int
    lineage_status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LineageInspectionResult:
    """Lineage verification status between source batch and export."""

    batch_id: str
    export_path: str
    is_synced: bool
    status: str
    source_sha256_matches: bool
    recorded_source_sha256: str
    current_source_sha256: str
    withdrawn_groups_present: list[str]
    unapproved_groups_present: list[str]
    new_approved_groups_missing: list[str]
    violations: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReconcileExecutionResult:
    """Result of safely reconciling an export after source modifications."""

    batch_id: str
    export_path: str
    reconciled_booking_groups: int
    lineage: LineageInspectionResult

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "export_path": self.export_path,
            "reconciled_booking_groups": self.reconciled_booking_groups,
            "lineage": self.lineage.to_dict(),
        }


class OperatorWorkspace:
    """Filesystem manager for local operator prospective artifacts."""

    def __init__(self, root_dir: Path | str) -> None:
        self.root = Path(root_dir).resolve()
        self.batches_dir = self.root / "batches"
        self.exports_dir = self.root / "exports"
        self.quarantine_dir = self.root / "quarantine"
        self.rehearsals_dir = self.root / "rehearsals"

    def initialize(self) -> None:
        """Ensure all required subdirectories exist."""
        for d in (self.batches_dir, self.exports_dir, self.quarantine_dir, self.rehearsals_dir):
            d.mkdir(parents=True, exist_ok=True)

    def list_batch_files(self) -> list[Path]:
        """Find all prospective batch JSON files in the workspace."""
        if not self.batches_dir.is_dir():
            return []
        return sorted(
            [p for p in self.batches_dir.glob("*.json") if not p.name.startswith(".tmp_")],
            key=lambda p: p.name,
        )

    def get_batch_path(self, batch_id: str) -> Path:
        """Resolve the path of a batch, confined to the workspace batches directory."""
        clean_id = _validate_identifier(batch_id, label="Batch identifier")
        direct = _confined_path(self.batches_dir, f"{clean_id}.json", label="Batch path")
        if direct.is_file():
            return direct
        if clean_id.endswith(".json"):
            named = _confined_path(self.batches_dir, clean_id, label="Batch path")
            if named.is_file():
                return named
        for path in self.list_batch_files():
            try:
                batch = ProspectiveBatch.load(path)
            except Exception:
                continue
            if batch.batch_id == clean_id:
                return path
        raise DatasetValidationError(
            f"Prospective batch '{mask_sensitive_token(clean_id)}' not found in workspace."
        )

    def get_export_path(self, batch_id: str) -> Path:
        """Resolve the default export path, confined to the workspace exports directory."""
        clean_id = _validate_identifier(batch_id, label="Export dataset identifier")
        return _confined_path(self.exports_dir, f"export_{clean_id}.json", label="Export path")


class OperatorService:
    """Local-first operator service orchestrating data governance operations."""

    def __init__(self, workspace: OperatorWorkspace) -> None:
        self.workspace = workspace
        self.workspace.initialize()

    @classmethod
    def from_directory(cls, directory: Path | str) -> OperatorService:
        return cls(OperatorWorkspace(directory))

    @contextmanager
    def _locked(self, path: Path) -> Iterator[None]:
        """Serialize a read-modify-write of ``path`` within this process.

        Two concurrent operator requests could otherwise both read the same batch
        version and each write back a result that drops the other's change (a lost
        update). One lock per resolved path closes that window. Cross-process
        coordination is a documented non-goal for the single-process local
        workbench (ADR-0051); the atomic writer still guarantees no torn file.
        """
        lock = _path_lock(path.resolve().as_posix())
        with lock:
            yield

    def _error_summary(self, path: Path, exc: Exception) -> BatchSummary:
        """Describe an unreadable batch file without echoing any of its content.

        The message is limited to the exception type so a corrupt file's contents
        — which may contain personal data — are never surfaced in the dashboard or
        API response.
        """
        return BatchSummary(
            batch_id=path.stem,
            file_path=str(path),
            schema_version="unknown",
            created_at="",
            total_submissions=0,
            approved_count=0,
            rejected_count=0,
            quarantined_count=0,
            pending_count=0,
            withdrawn_count=0,
            canonical_sha256="",
            error=f"Unreadable batch file ({type(exc).__name__}); content not shown.",
        )

    def _load_batch(self, path: Path) -> ProspectiveBatch:
        """Load a batch, converting any read or parse failure into a clean error.

        A corrupt or partially written file must not become an unhandled 500 or,
        worse, be silently treated as an empty batch. The message names the failure
        type only, so no file content is echoed.
        """
        try:
            return ProspectiveBatch.load(path)
        except Exception as exc:
            raise DatasetValidationError(
                f"Batch file '{path.name}' is unreadable or corrupt "
                f"({type(exc).__name__}); it must be repaired or removed before use."
            ) from exc

    def _load_export_dataset(self, path: Path) -> Any:
        """Load an export, converting any read or parse failure into a clean error."""
        try:
            return load_longitudinal_dataset(path)
        except Exception as exc:
            raise DatasetValidationError(
                f"Export file '{path.name}' is unreadable or corrupt "
                f"({type(exc).__name__}); regenerate the export before use."
            ) from exc

    def get_status(self) -> dict[str, Any]:
        """Return workspace overview: counts, storage locations, and readiness."""
        batches = self.list_batches()
        latest_rehearsal = self.get_latest_rehearsal()
        readable = [b for b in batches if b.error is None]
        return {
            "operator_enabled": True,
            "workspace_root": str(self.workspace.root),
            "batches_count": len(batches),
            "unreadable_batches_count": len(batches) - len(readable),
            "total_submissions": sum(b.total_submissions for b in readable),
            "total_pending_review": sum(b.pending_count for b in readable),
            "total_approved": sum(b.approved_count for b in readable),
            "total_withdrawn": sum(b.withdrawn_count for b in readable),
            "latest_rehearsal_passed": (
                latest_rehearsal.get("software_rehearsal_passed") if latest_rehearsal else None
            ),
            "is_synthetic_environment": all(b.batch_id != JOURNAL_BATCH_ID for b in batches),
        }

    def seed_synthetic_fixture(
        self,
        batch_id: str = "SYNTHETIC_BATCH_001",
        *,
        salt: str = DEFAULT_REHEARSAL_SALT,
        allow_existing: bool = False,
    ) -> BatchSummary:
        """Seed a labelled synthetic batch fixture into the operator workspace.

        Seeding never overwrites an existing batch by default: the target file is
        created with an exclusive write, so a repeated seed refuses rather than
        silently destroying a batch's review and withdrawal history. Pass
        ``allow_existing=True`` only for an explicit, operator-confirmed reset, or
        choose a distinct ``batch_id``.
        """
        clean_id = _validate_identifier(batch_id, label="Batch identifier")
        path = _confined_path(self.workspace.batches_dir, f"{clean_id}.json", label="Batch path")
        _refuse_symlink(path, label="synthetic batch")
        with self._locked(path):
            if path.exists() and not allow_existing:
                raise DatasetValidationError(
                    f"Prospective batch '{mask_sensitive_token(clean_id)}' already exists at "
                    f"'{path.name}'. Refusing to overwrite it, because doing so would erase its "
                    "review and withdrawal history. Choose a different batch_id or confirm an "
                    "explicit reset."
                )
            batch = build_primary_batch(salt=salt)
            batch.batch_id = clean_id
            batch.save(path)
            return self._summarize_batch(batch, path)

    def append_journal_submissions(self, submissions: list[ProspectiveSubmission]) -> list[str]:
        """Add contributed bookings to the journal cohort and return the ids actually added.

        One growing batch, because the intake thresholds are about a cohort and a separate
        batch per collection would never reach them. Existing reviews and withdrawals are
        untouched, and a submission id that is already present is left as it is, so a
        collection interrupted halfway can simply be run again.
        """
        path = _confined_path(
            self.workspace.batches_dir, f"{JOURNAL_BATCH_ID}.json", label="Batch path"
        )
        _refuse_symlink(path, label="journal cohort")
        with self._locked(path):
            if path.is_file():
                batch = self._load_batch(path)
            else:
                batch = ProspectiveBatch(
                    batch_id=JOURNAL_BATCH_ID, created_at=datetime.now(tz=UTC)
                )
            present = {s.submission_id for s in batch.submissions}
            added = [s for s in submissions if s.submission_id not in present]
            for submission in added:
                accepted, diagnostics = intake_prospective_submission(submission)
                if not accepted:
                    raise SecurityError(
                        "A journal entry failed the personal-data scan and nothing was "
                        f"collected: {diagnostics}"
                    )
            if added:
                batch.submissions.extend(added)
                batch.save(path)
            return [s.submission_id for s in added]

    def withdraw_journal_submission(self, submission_id: str) -> str:
        """Withdraw a contribution at the contributor's own request.

        Returns ``withdrawn``, ``already_withdrawn`` or ``not_found``. An export that
        already includes the booking is regenerated without it before this returns, so the
        workspace holds no research file with a withdrawn booking in it.
        """
        path = _confined_path(
            self.workspace.batches_dir, f"{JOURNAL_BATCH_ID}.json", label="Batch path"
        )
        if not path.is_file():
            return "not_found"
        with self._locked(path):
            batch = self._load_batch(path)
            target = next(
                (s for s in batch.submissions if s.submission_id == submission_id), None
            )
            if target is None:
                return "not_found"
            already = target.consent.withdrawn or target.review_status == ReviewStatus.WITHDRAWN
            if not already:
                withdraw_submission(
                    batch,
                    submission_id=submission_id,
                    reason="Withdrawn by the contributor in the outcome journal",
                    operator="outcome_journal",
                )
                batch.save(path)
            self._erase_from_export(JOURNAL_BATCH_ID)
        return "already_withdrawn" if already else "withdrawn"

    def list_batches(self) -> list[BatchSummary]:
        """List summaries of all batches, surfacing any that cannot be read.

        A batch file that is corrupt or only partially written is reported with an
        ``error`` summary instead of being silently dropped, so it stays visible in
        the dashboard.
        """
        summaries: list[BatchSummary] = []
        for path in self.workspace.list_batch_files():
            try:
                batch = ProspectiveBatch.load(path)
            except Exception as exc:  # any read or parse failure is surfaced, never hidden
                summaries.append(self._error_summary(path, exc))
                continue
            summaries.append(self._summarize_batch(batch, path))
        return summaries

    def inspect_batch(self, batch_id: str) -> BatchInspectionResult:
        """Inspect a prospective batch, running validation and a full PII scan."""
        path = self.workspace.get_batch_path(batch_id)
        batch = self._load_batch(path)
        summary = self._summarize_batch(batch, path)

        # 1. PII scan across every operator-supplied text and identifier field,
        #    not only review_notes: review rationales, reviewer/operator
        #    identifiers, withdrawal reasons and consent withdrawal reasons all
        #    pass through the same scanner.
        pii_findings = scan_batch_text_fields(batch)

        pii_scan = {
            "passed": len(pii_findings) == 0,
            "findings_count": len(pii_findings),
            "findings": pii_findings,
        }

        # 2. Schema and scientific audit
        audit_report_obj = validate_prospective_batch(batch)
        audit_report = {
            "batch_id": audit_report_obj.batch_id,
            "total_submissions": audit_report_obj.total_submissions,
            "total_passengers": audit_report_obj.total_passengers,
            "unique_trains": sorted(audit_report_obj.unique_trains),
            "unique_journey_dates": sorted(audit_report_obj.unique_journey_dates),
            "class_distribution": dict(audit_report_obj.class_distribution),
            "quota_distribution": dict(audit_report_obj.quota_distribution),
            "quality_warnings": list(audit_report_obj.quality_warnings),
            "structural_errors": list(audit_report_obj.structural_errors),
            "is_technically_eligible": audit_report_obj.is_technically_eligible,
            "is_scientifically_adequate": audit_report_obj.is_scientifically_adequate,
            "is_model_training_approved": audit_report_obj.is_model_training_approved,
        }

        # 3. Submissions serialized safely
        submissions_dict: list[dict[str, Any]] = [s.to_dict() for s in batch.submissions]
        withdrawal_log_dict: list[dict[str, Any]] = [w.to_dict() for w in batch.withdrawal_log]

        return BatchInspectionResult(
            summary=summary,
            pii_scan=pii_scan,
            audit_report=audit_report,
            submissions=submissions_dict,
            withdrawal_log=withdrawal_log_dict,
        )

    def review_submission(
        self,
        batch_id: str,
        *,
        submission_id: str,
        action: str,
        reviewer: str,
        rationale: str,
    ) -> ReviewSubmissionResult:
        """Record an operator review decision for a single submission.

        Every operator-supplied field is scanned for personal data regardless of
        the chosen action, so a rejected or quarantined review cannot be used to
        persist — or return — a value an approval would have refused. The
        read-modify-write is serialized so a concurrent review or withdrawal
        cannot be silently overwritten (a lost update).
        """
        path = self.workspace.get_batch_path(batch_id)
        clean_sub_id = _validate_identifier(submission_id, label="Submission identifier")

        clean_reviewer = reviewer.strip()
        if not clean_reviewer:
            raise DatasetValidationError("Reviewer identifier is required.")

        clean_rationale = rationale.strip()
        if not clean_rationale:
            raise DatasetValidationError("Review rationale is required.")

        try:
            review_action = ReviewStatus(action.lower().strip())
        except ValueError as exc:
            raise DatasetValidationError(
                f"Invalid review action: '{action}'. Permitted actions: {[s.value for s in ReviewStatus]}"
            ) from exc

        for label, text_val in (("reviewer", clean_reviewer), ("rationale", clean_rationale)):
            if text_val:
                pii = scan_for_personal_data(text_val, path=label)
                if pii:
                    raise SecurityError(
                        f"Cannot record review: personal data detected in {label}: {pii}"
                    )

        with self._locked(path):
            batch = self._load_batch(path)
            target_sub = next(
                (s for s in batch.submissions if s.submission_id == clean_sub_id), None
            )
            if target_sub is None:
                raise DatasetValidationError(
                    f"Submission '{mask_sensitive_token(clean_sub_id)}' not found in batch "
                    f"'{mask_sensitive_token(batch_id)}'."
                )

            if target_sub.review_notes:
                pii = scan_for_personal_data(target_sub.review_notes, path="review_notes")
                if pii:
                    raise SecurityError(
                        f"Cannot record review: personal data detected in existing review notes: {pii}"
                    )

            review_batch(
                batch,
                action=review_action,
                reviewer=clean_reviewer,
                rationale=clean_rationale,
                submission_id=clean_sub_id,
            )
            batch.save(path)

            return ReviewSubmissionResult(
                submission_id=clean_sub_id,
                action=review_action.value,
                reviewer=clean_reviewer,
                reviewed_at=datetime.now(tz=UTC).isoformat(),
                rationale=clean_rationale,
                batch_sha256=compute_canonical_batch_sha256(batch),
                batch_summary=self._summarize_batch(batch, path),
            )

    def withdraw_submission(
        self,
        batch_id: str,
        *,
        submission_id: str,
        reason: str,
        operator: str,
    ) -> WithdrawSubmissionResult:
        """Record a participant consent withdrawal and erase the booking.

        An export that already exists is regenerated without it before this returns.
        The withdrawal reason and operator identifier are scanned for personal
        data before persistence, and the read-modify-write is serialized against
        concurrent reviews and withdrawals.
        """
        path = self.workspace.get_batch_path(batch_id)
        clean_sub_id = _validate_identifier(submission_id, label="Submission identifier")

        clean_op = operator.strip()
        if not clean_op:
            raise DatasetValidationError("Operator identifier is required.")

        clean_reason = reason.strip()
        if not clean_reason:
            raise DatasetValidationError("Withdrawal reason is required.")

        for label, text_val in (("operator", clean_op), ("reason", clean_reason)):
            pii = scan_for_personal_data(text_val, path=label)
            if pii:
                raise SecurityError(
                    f"Cannot record withdrawal: personal data detected in {label}: {pii}"
                )

        with self._locked(path):
            batch = self._load_batch(path)
            target_sub = next(
                (s for s in batch.submissions if s.submission_id == clean_sub_id), None
            )
            if target_sub is None:
                raise DatasetValidationError(
                    f"Submission '{mask_sensitive_token(clean_sub_id)}' not found in batch "
                    f"'{mask_sensitive_token(batch_id)}'."
                )

            withdraw_submission(
                batch,
                submission_id=clean_sub_id,
                reason=clean_reason,
                operator=clean_op,
            )
            batch.save(path)
            self._erase_from_export(batch_id)

            latest_record = batch.withdrawal_log[-1] if batch.withdrawal_log else None
            record_dict = latest_record.to_dict() if latest_record else {}

            return WithdrawSubmissionResult(
                submission_id=clean_sub_id,
                operator=clean_op,
                reason=clean_reason,
                withdrawn_at=datetime.now(tz=UTC).isoformat(),
                batch_sha256=compute_canonical_batch_sha256(batch),
                audit_record=record_dict,
                batch_summary=self._summarize_batch(batch, path),
            )

    def _erase_from_export(self, batch_id: str) -> None:
        """Regenerate an existing export so it holds no withdrawn booking.

        The batch is saved first. If this fails the withdrawal still stands, and repeating
        it or reconciling finishes the job.
        """
        if not self.workspace.get_export_path(batch_id).is_file():
            return
        try:
            self.reconcile_export(batch_id)
        except (DatasetValidationError, OSError) as exc:
            raise DatasetValidationError(
                "The booking was withdrawn and erased from the batch, but the existing export "
                f"could not be regenerated and may still contain it. Reconcile it: {exc}"
            ) from exc

    def preview_export(self, batch_id: str) -> ExportPreviewResult:
        """Preview longitudinal export without writing to disk."""
        path = self.workspace.get_batch_path(batch_id)
        batch = self._load_batch(path)

        # Generate in-memory longitudinal dataset
        dataset = export_batch_to_longitudinal(
            batch,
            dataset_id=f"PREVIEW_{batch.batch_id}",
            source_id="operator_preview",
            require_all_approved=False,
            export_timestamp=datetime.now(tz=UTC),
        )

        total_passengers = sum(len(bg.passengers) for bg in dataset.booking_groups)
        preview_groups: list[dict[str, Any]] = [
            bg.to_dict() for bg in dataset.booking_groups[:10]
        ]

        approved_count = sum(
            1 for s in batch.submissions if s.review_status is ReviewStatus.APPROVED
        )
        excluded_count = len(batch.submissions) - approved_count

        return ExportPreviewResult(
            batch_id=batch.batch_id,
            total_considered=len(batch.submissions),
            approved_count=approved_count,
            excluded_count=excluded_count,
            booking_groups_count=len(dataset.booking_groups),
            passenger_reservations_count=total_passengers,
            preview_booking_groups=preview_groups,
        )

    def execute_export(
        self,
        batch_id: str,
        *,
        dataset_id: str | None = None,
        source_id: str | None = None,
    ) -> ExportExecutionResult:
        """Atomically export approved submissions to a longitudinal dataset.

        The source batch's full text is scanned for personal data by the export
        primitive, so a batch that violates the privacy rules cannot be exported,
        including by invoking export directly. The destination is confined to the
        workspace export directory and a pre-existing symbolic link there is
        refused, so an export cannot be redirected outside the workspace.
        """
        path = self.workspace.get_batch_path(batch_id)
        batch = self._load_batch(path)

        export_path = self.workspace.get_export_path(batch.batch_id)
        _refuse_symlink(export_path, label="export dataset")
        effective_dataset_id = dataset_id or f"EXPORT_{batch.batch_id}"
        effective_source_id = source_id or f"operator_batch_{batch.batch_id}"

        # The export primitive scans the whole batch and raises SecurityError when
        # any personal-data pattern is present, before anything is written.
        dataset = export_batch_to_longitudinal(
            batch,
            dataset_id=effective_dataset_id,
            source_id=effective_source_id,
            require_all_approved=False,
            export_timestamp=datetime.now(tz=UTC),
        )

        with self._locked(export_path):
            dataset.save(export_path)

        lineage = verify_export_lineage(batch, dataset)
        total_passengers = sum(len(bg.passengers) for bg in dataset.booking_groups)

        return ExportExecutionResult(
            batch_id=batch.batch_id,
            dataset_id=effective_dataset_id,
            export_path=str(export_path),
            source_batch_sha256=compute_canonical_batch_sha256(batch),
            booking_groups_count=len(dataset.booking_groups),
            passenger_reservations_count=total_passengers,
            lineage_status=lineage.status.value,
        )

    def inspect_lineage(
        self, batch_id: str, export_path: Path | str | None = None
    ) -> LineageInspectionResult:
        """Verify export lineage against the current source batch."""
        path = self.workspace.get_batch_path(batch_id)
        batch = self._load_batch(path)

        resolved_export = (
            Path(export_path).resolve()
            if export_path
            else self.workspace.get_export_path(batch.batch_id)
        )
        if not resolved_export.is_file():
            raise DatasetValidationError(
                f"Export dataset not found at '{resolved_export}'. Generate an export first."
            )

        dataset = self._load_export_dataset(resolved_export)
        lineage = verify_export_lineage(batch, dataset)
        recorded_sha = str(dataset.metadata.get("source_batch_sha256", ""))
        current_sha = compute_canonical_batch_sha256(batch)

        return LineageInspectionResult(
            batch_id=batch.batch_id,
            export_path=str(resolved_export),
            is_synced=lineage.is_synced,
            status=lineage.status.value,
            source_sha256_matches=lineage.source_sha256_matches,
            recorded_source_sha256=recorded_sha,
            current_source_sha256=current_sha,
            withdrawn_groups_present=list(lineage.withdrawn_groups_present),
            unapproved_groups_present=list(lineage.unapproved_groups_present),
            new_approved_groups_missing=list(lineage.new_approved_groups_missing),
            violations=list(lineage.violations),
        )

    def reconcile_export(
        self, batch_id: str, export_path: Path | str | None = None
    ) -> ReconcileExecutionResult:
        """Safely reconcile and regenerate export to eliminate withdrawn or unapproved records."""
        path = self.workspace.get_batch_path(batch_id)
        batch = self._load_batch(path)

        resolved_export = (
            Path(export_path).resolve()
            if export_path
            else self.workspace.get_export_path(batch.batch_id)
        )
        if not resolved_export.is_file():
            raise DatasetValidationError(
                f"Export dataset not found at '{resolved_export}'. Reconcile requires an existing export."
            )
        _refuse_symlink(resolved_export, label="reconciled export dataset")

        current_dataset = self._load_export_dataset(resolved_export)
        with self._locked(resolved_export):
            reconciled, lineage = reconcile_and_regenerate_export(
                batch,
                current_dataset,
                resolved_export,
                overwrite=True,
                export_timestamp=datetime.now(tz=UTC),
            )
        recorded_sha = str(reconciled.metadata.get("source_batch_sha256", ""))
        current_sha = compute_canonical_batch_sha256(batch)

        lineage_res = LineageInspectionResult(
            batch_id=batch.batch_id,
            export_path=str(resolved_export),
            is_synced=lineage.is_synced,
            status=lineage.status.value,
            source_sha256_matches=lineage.source_sha256_matches,
            recorded_source_sha256=recorded_sha,
            current_source_sha256=current_sha,
            withdrawn_groups_present=list(lineage.withdrawn_groups_present),
            unapproved_groups_present=list(lineage.unapproved_groups_present),
            new_approved_groups_missing=list(lineage.new_approved_groups_missing),
            violations=list(lineage.violations),
        )

        return ReconcileExecutionResult(
            batch_id=batch.batch_id,
            export_path=str(resolved_export),
            reconciled_booking_groups=len(reconciled.booking_groups),
            lineage=lineage_res,
        )

    def run_rehearsal(
        self,
        *,
        salt: str | None = None,
        run_timestamp: datetime | None = None,
    ) -> RehearsalReport:
        """Execute a deterministic offline synthetic rehearsal in the workspace.

        The whole run is serialized per rehearsal workspace so two concurrent
        invocations cannot race on the same execution identity and overwrite each
        other's archive. Each run still receives its own unique ``runs/`` and
        ``quarantine/`` directory, so serialization is about atomicity, not about
        discarding history.
        """
        rehearsal_ws = self.workspace.rehearsals_dir / "latest"
        rehearsal_ws.mkdir(parents=True, exist_ok=True)
        with self._locked(rehearsal_ws):
            return run_prospective_rehearsal(
                rehearsal_ws,
                salt=salt,
                run_timestamp=run_timestamp,
            )

    def get_latest_rehearsal(self) -> dict[str, Any] | None:
        """Read the latest rehearsal report if present."""
        report_path = (
            self.workspace.rehearsals_dir / "latest" / "reports" / "rehearsal_report.json"
        )
        if not report_path.is_file():
            return None
        try:
            return json.loads(report_path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _summarize_batch(self, batch: ProspectiveBatch, path: Path) -> BatchSummary:
        approved = sum(1 for s in batch.submissions if s.review_status is ReviewStatus.APPROVED)
        rejected = sum(1 for s in batch.submissions if s.review_status is ReviewStatus.REJECTED)
        quarantined = sum(1 for s in batch.submissions if s.review_status is ReviewStatus.QUARANTINED)
        pending = sum(1 for s in batch.submissions if s.review_status is ReviewStatus.PENDING_REVIEW)
        withdrawn = sum(1 for s in batch.submissions if s.review_status is ReviewStatus.WITHDRAWN)

        return BatchSummary(
            batch_id=batch.batch_id,
            file_path=str(path),
            schema_version=batch.schema_version,
            created_at=batch.created_at.isoformat(),
            total_submissions=len(batch.submissions),
            approved_count=approved,
            rejected_count=rejected,
            quarantined_count=quarantined,
            pending_count=pending,
            withdrawn_count=withdrawn,
            canonical_sha256=compute_canonical_batch_sha256(batch),
        )
