# ADR-0051: Operator Security, Privacy and Data Integrity Hardening

- **Status:** Accepted
- **Date:** 2026-11-08
- **Decision owner:** Project maintainers
- **Related:** ADR-0007, ADR-0044, ADR-0045, ADR-0046, ADR-0047, ADR-0048, ADR-0049, ADR-0050, docs/architecture/API_CONTRACT.md, docs/SECURITY_AND_PRIVACY.md, docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md, docs/technical/TESTING_STRATEGY.md

## Context

ADR-0050 delivered the local operator workbench: a typed operator service layer, loopback-gated `/v1/operator/*` routes, a Next.js workbench, and a 15-gate synthetic rehearsal. A follow-on reliability audit of that workbench — reviewing the actual persisted, returned and on-disk behaviour rather than the happy path — found defects that could destroy local data, leak personal data into a persisted value, hide a corrupt batch, or report a lifecycle mutation that never happened:

1. **Accidental data destruction.** `seed_synthetic_fixture()` wrote the synthetic batch unconditionally. Re-seeding the default `SYNTHETIC_BATCH_001` silently replaced an existing batch, erasing its submissions, review decisions and withdrawal log.
2. **Rehearsal run collision.** A repeated rehearsal with the same `--timestamp` derived the same `run_id`, and therefore the same `runs/{run_id}` and `quarantine/{run_id}` directories. The code then `shutil.rmtree`'d the quarantine directory, deleting a previous run's evidence.
3. **Workspace path safety.** Batch and export file names were not uniformly validated as identifiers, so a name that resolved outside the workspace — or a symbolic link matching an expected artifact — could redirect a write.
4. **Privacy enforcement boundary.** The personal-data scan was applied inconsistently. A review rationale or operator identifier written under a *rejected* or *quarantined* action, a withdrawal reason, or a direct export call could persist a value an approval would have refused; unreadable batch files could also surface content in a diagnostic.
5. **Hidden or inconsistent lifecycle state.** A corrupt or partially written batch file could be dropped from the dashboard list; two concurrent reviews against one batch could each read the same version and write back a result that dropped the other's change (a lost update); on Windows the atomic commit could fail with a transient sharing violation.

Constraints: local-first and offline (ADR-0007) with no external database; the operator workbench is a single local process; and no requirement justifies weakening the existing privacy or abstention rules.

## Decision

Harden the operator workbench along five boundaries, each with the smallest sufficient mechanism.

1. **Seeding never overwrites by default.** `seed_synthetic_fixture()` gains `allow_existing: bool = False`; the target is created exclusively and a repeated seed refuses with a message that names the erased history. The API reports it as `409 BATCH_ALREADY_EXISTS` rather than a generic validation failure. An intentional reset must choose a distinct `batch_id` or confirm an explicit reset.

2. **Deterministic report content, unique execution identity.** The rehearsal keeps the deterministic `run_id` (derived from the timestamp) inside the report, and adds a separate, unique-per-invocation `execution_id` used for the `runs/` archive and the `quarantine/` evidence directory. `canonical_dict()` excludes both `workspace` and `execution_id` because neither is reproducible by design; the reproducible part is the gate evidence. The destructive `rmtree` cleanup is removed — a unique directory name is the isolation, not a cleanup step.

3. **Confined workspace paths.** Every batch or export path is derived only through `_validate_identifier` (a single opaque token; rejects path separators, `..`, a leading dot, and reserved characters), `_confined_path` (resolves the candidate and requires its parent to equal the base directory), and `_refuse_symlink` (refuses to write through a symbolic link whose name matches an expected artifact). Malformed identifiers are redacted in errors with `mask_sensitive_token`.

4. **One privacy boundary for every field and every path.** `scan_for_personal_data` is applied to reviewer identifier and rationale for *every* action, operator identifier and withdrawal reason, existing review notes, and — through `scan_batch_text_fields` — the whole batch on inspection. Export preview, export execution and reconciliation re-run the batch-level gate, so a rejected action, a withdrawal, or a direct export call cannot bypass it. Diagnostics name the field and a masked token, never the raw value; an unreadable batch is described by its failure type only.

5. **Reliable lifecycle mutations.** A per-path process-wide re-entrant lock (`_path_lock`) serializes each batch file's read-modify-write so a concurrent review or withdrawal cannot cause a lost update. Corrupt batches are surfaced (`BatchSummary.error`, `unreadable_batches_count`) instead of being dropped, and `_load_batch` converts a parse failure into a clean typed error rather than a 500 or a silently empty batch. `atomic_write_*` and `atomic_copy_file` commit through `_replace_with_retry`, a bounded retry around `os.replace` that tolerates a transient Windows sharing violation while still re-raising a persistent permission error.

The frontend mirrors this contract: unreadable batches are shown with an alert; a refused duplicate seed is a safe notice, never an error; a destructive re-export over an existing export requires confirmation; the unique execution identity is displayed; and a failed refresh is separated from a failed mutation so a review or withdrawal is never shown as succeeding when only the reload failed.

## Alternatives considered

- **Overwrite-on-seed with a timestamped backup.** Rejected. It still replaces the live record, and the review and withdrawal history is precisely the artifact that must survive.
- **Derive the rehearsal storage identity from the timestamp plus the configuration.** Rejected. An identity computed from configuration is not unique when the configuration repeats, which is exactly the case the audit found.
- **Keep destructive directory cleanup and add a "latest run" pointer.** Rejected. Cleanup is what destroyed the previous evidence; a unique name is simpler and lossless.
- **Scan only `review_notes` (the prior behaviour).** Rejected. A finding can be moved into any other field, so the boundary must cover every operator-supplied field.
- **Introduce a database or an external lock manager for concurrency.** Rejected. ADR-0007 forbids external runtime dependencies, and the workbench is a single local process; a per-path in-process lock is the smallest reliable mechanism.
- **Treat loopback as authentication.** Rejected as a claim. Loopback limits exposure to the same machine; it does not authenticate a user, and the remaining same-machine trust boundary is stated rather than implied.

## Consequences

- A deliberate re-seed now requires a distinct `batch_id` or an explicit, operator-confirmed reset. This is a behaviour change to the seeding route and is intentional.
- Concurrency safety is per-process. A second process editing the same workspace concurrently is a documented non-goal; no external database or cross-process lock is introduced.
- The personal-data scanner remains a heuristic regex safeguard. It reduces the chance of persisting common personal-data patterns; it does not guarantee zero personal data, and no such guarantee is claimed. Legitimate non-identifying audit metadata (pseudonyms, timestamps, batch digests, masked findings) is preserved.
- Operator mutations and reads remain gated by `require_local_operator`, disabled by default and restricted to loopback clients. This is a same-machine exposure boundary, not user authentication.

## Validation

Defects fixed, each with a regression test:

- Repeated seed refuses without destroying the existing batch — `backend/tests/data/test_operator.py`, `backend/tests/api/test_operator_api.py` (409 `BATCH_ALREADY_EXISTS`), and the Playwright journey `a repeated seed is refused without destroying the existing batch`.
- Rehearsal run isolation and unique execution identity — `backend/tests/data/test_rehearsal.py`; `canonical_dict()` reproducibly excludes `workspace` and `execution_id`.
- Path confinement, symlink refusal and malformed-identifier redaction — `backend/tests/data/test_operator.py` (symlink cases skip where the platform forbids symlinks).
- Personal data refused for every action and every field, and refused on export preview/execution/reconciliation — `backend/tests/data/test_operator.py`, `backend/tests/api/test_operator_api.py`, and the Playwright journey `a personal-data review rationale is visibly refused, never a false success`.
- Corrupt batch surfaced rather than dropped, and converted to a clean error — `backend/tests/data/test_operator.py`, `backend/tests/api/test_operator_api.py`.
- Concurrent review/withdrawal cannot lose an update — `backend/tests/data/test_operator.py`.
- Windows atomic-replace retry — `backend/tests/data/test_io.py`.

Checks run on this change (local machine, Python 3.13.5, Node 20; the CI matrix runs Python 3.11):

- `cd backend && python -m ruff check railconfirm/ tests/` → exit 0.
- `cd backend && python -m mypy` → success, no issues in 52 source files.
- `cd backend && python -m pytest tests/ --cov=railconfirm --cov-report=term-missing --cov-fail-under=90 -q` → exit 0, 1,344 passed, 2 skipped, 92.56% total coverage (90% required).
- `cd frontend && npm run type-check` / `npm run lint` / `npm run build` → exit 0.
- `cd frontend && npm test` → exit 0, 147 passed across 8 files.
- `cd frontend && npm run test:e2e` → exit 0, 10 Playwright Chromium tests passed.
- `python scripts/smoke_full_stack.py` → exit 0, 11 checks over loopback sockets.
- `python scripts/check_repository_hygiene.py` → exit 0, 22 required files and 317 tracked files scanned.

GitHub Actions was not run for this change; only the local commands above were executed. ADR-0050's recorded counts (1,303 backend tests, 144 frontend, 8 Playwright) are a historical snapshot of that milestone and are not edited here; the current counts are recorded in this ADR, `CHANGELOG.md` and `docs/DEVELOPMENT_LOG.md`.
