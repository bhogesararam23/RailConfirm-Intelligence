# ADR-0052: Withdrawal Terminality and One Audited Route per Lifecycle Transition

- **Status:** Accepted
- **Date:** 2026-11-08
- **Decision owner:** Project maintainers
- **Related:** ADR-0043, ADR-0044, ADR-0045, ADR-0046, ADR-0050, ADR-0051, docs/architecture/API_CONTRACT.md, docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md, docs/data/DATA_CONTRACT.md, docs/SECURITY_AND_PRIVACY.md

## Context

A post-ADR-0051 audit of the prospective lifecycle checked each governance transition against the code that enforces it, rather than against the happy path. Three defects in `backend/railconfirm/data/prospective.py` and its entry points were confirmed and reproduced:

1. **Withdrawal was not terminal.** `review_batch()` applied a reviewed status to every targeted submission, and only the `APPROVED` branch carried guards. A later `REJECTED`, `QUARANTINED` or `PENDING_REVIEW` action silently overwrote `ReviewStatus.WITHDRAWN` while `consent.withdrawn` stayed `True`. The audit report then disagreed with itself: `review_status_counts` showed `rejected: 1, withdrawn: 0` while `withdrawn_submissions` and the operator `withdrawn_count` still read `1`. The workbench displayed "Rejected" for a participant who had withdrawn, and a subsequent genuine withdrawal recorded `prior_review_status="rejected"`.

2. **A second, unaudited withdrawal route existed.** `ReviewStatus.WITHDRAWN` was an accepted value of `review_batch(action=...)`, exposed as `prospective review --action withdraw` and as `OperatorService.review_submission(action="withdrawn")`. Reached that way, withdrawal set only `review_status`; it wrote no `consent.withdrawn`, no `consent.withdrawn_at`, no `withdrawal_reason` and no `WithdrawalAuditRecord`. The result was a submission that *looked* withdrawn but carried none of the recorded consent evidence that export and lineage checks rely on.

3. **The consent-basis gate drifted from its own contract.** `validate_prospective_batch()`'s `is_consent_valid` compared consent bases against an inline literal set `{"explicit_opt_in", "user_initiated_submission", "research_partner_authorized"}`. `ConsentMetadata` refuses `research_partner_authorized`, and `docs/data/DATA_CONTRACT.md` documents `institutional_research_agreement` instead — so the gate accepted a value the schema rejects and rejected a value the contract permits. The permitted set therefore had two definitions that could diverge silently.

A fourth, smaller inconsistency was confirmed across modules: ADR-0050 and the API contract and privacy policy all name the non-loopback refusal `LOCAL_OPERATOR_REQUIRED`, while `require_local_operator` raised `NON_LOCAL_ACCESS_FORBIDDEN`.

Constraints: local-first and offline (ADR-0007); no external database or lock manager; and no weakening of any privacy, consent or abstention gate to make a test pass.

## Decision

1. **A lifecycle transition has exactly one audited route, and a review is not withdrawal.** `review_batch()` refuses `action == ReviewStatus.WITHDRAWN` and directs the caller to `withdraw_submission()`, the single path that writes the consent evidence and appends the `WithdrawalAuditRecord`. The CLI `prospective review` action choices are reduced to `approve`, `reject`, `quarantine`; the `withdraw` subcommand remains the supported route. The review request schema no longer advertises a withdrawal action.

2. **Withdrawal is terminal.** Every review action is refused for a submission whose consent was withdrawn (either `consent.withdrawn` or `review_status == WITHDRAWN`). The refusal is a `SecurityError`; no field of the submission is mutated. A withdrawn submission can only be withdrawn again — a repeated, idempotent withdrawal that preserves the original timestamp and appends its own audit record.

3. **A refusal is reported under the code its contract names.** The terminal-withdrawal refusal maps to `409 CONSENT_WITHDRAWN` in the API, distinct from the `400 PERSONAL_DATA_DETECTED` used for contaminated input, so a client can tell a state conflict from a rejected value. The non-loopback refusal is reported as `403 LOCAL_OPERATOR_REQUIRED`, matching ADR-0050 and the published contract; the implementation's second spelling was removed.

4. **A permitted-value set has one definition.** `is_consent_valid` reads `PERMITTED_CONSENT_BASES`, the same module constant `ConsentMetadata` enforces and `DATA_CONTRACT.md` documents, so a schema, a gate and a specification cannot drift apart.

The frontend mirrors the terminal rule: a withdrawn submission opens a read-only decision form with the remedy stated, the invalid `flagged_for_clarification` option is removed, and the select and save control are disabled so the UI never offers an operation the API will refuse.

## Alternatives considered

- **Allow review to overwrite withdrawal, and warn in the UI.** Rejected. The participant's withdrawal is a consent fact, not a review preference; a UI warning does not make overwriting it permissible, and the audit report would still contradict itself.
- **Keep `--action withdraw` and make it call `withdraw_submission()` internally.** Rejected. Two entry points that both reach the same state through different code paths invite the maintenance defect that already occurred; one audited route is smaller and testable.
- **Make the terminal-withdrawal refusal a `400`, reusing `PERSONAL_DATA_DETECTED`.** Rejected. The two refusals have different causes and different remediations; a client that cannot distinguish a contaminated field from a closed lifecycle will retry the wrong thing.
- **Correct the documentation to `NON_LOCAL_ACCESS_FORBIDDEN`.** Rejected. ADR-0050 is an accepted record that names `LOCAL_OPERATOR_REQUIRED`, and the API contract and privacy policy agree; aligning the implementation to its own accepted decision is the smaller, faithful correction.
- **Introduce a persisted lifecycle state machine.** Rejected as unnecessary. The existing `ReviewStatus`, `consent.withdrawn` and `WithdrawalAuditRecord` already carry the needed state; the defect was a missing guard and a duplicate route, not a missing model.

## Consequences

- A withdrawn submission is permanently excluded from review and from export, and every audit surface (`review_status_counts`, `withdrawn_submissions`, the operator summary `withdrawn_count`, the withdrawal log) now stays mutually consistent.
- The CLI and API surface for `review` no longer accepts `withdraw`; this is an intentional, documented contract change. Clients that used the removed action must call the dedicated withdrawal route.
- `409 CONSENT_WITHDRAWN` is added to the published error contract; a node that only knows `400 PERSONAL_DATA_DETECTED` for review failures can still read `error` and `details[0].code`.
- No prediction mathematics, model-promotion rule or abstention behaviour is involved; none was touched.

## Validation

Defects reproduced before fixing, each with a regression test that failed against the defective code:

- Withdrawal not terminal — `test_review_action_cannot_supersede_participant_withdrawal` (`backend/tests/data/test_prospective.py`), `test_review_submission_cannot_supersede_a_withdrawal` (`backend/tests/data/test_operator.py`), `test_operator_api_withdrawal_is_terminal` (`backend/tests/api/test_operator_api.py`).
- Second withdrawal route — `test_review_batch_refuses_the_withdrawal_action` and `test_repeated_withdrawal_after_a_refused_review_keeps_the_lifecycle_consistent` (`backend/tests/data/test_prospective.py`), `test_review_submission_refuses_the_withdrawn_action` (`backend/tests/data/test_operator.py`), `test_prospective_review_has_no_withdrawal_action` (`backend/tests/data/test_intake_cli.py`).
- Consent-basis drift — `test_consent_gate_accepts_every_permitted_basis` (`backend/tests/data/test_prospective.py`).
- Loopback refusal code — existing loopback tests in `backend/tests/api/test_operator_api.py` now assert `LOCAL_OPERATOR_REQUIRED`.
- Frontend terminal-withdrawal rendering — `SubmissionReviewView treats a withdrawn submission as terminal and read-only` and `SubmissionReviewView exposes only real review actions for a pending submission` (`frontend/src/components/operator/__tests__/operatorViews.test.tsx`).

Checks run on this change (local machine, Python 3.13.5, Node 20; the CI matrix runs Python 3.11):

- `cd backend && python -m ruff check railconfirm/ tests/` → exit 0.
- `cd backend && python -m mypy` → success, no issues in 52 source files.
- `cd backend && python -m pytest tests/ --cov=railconfirm --cov-report=term-missing --cov-fail-under=90 -q` → exit 0, 1,352 passed, 2 skipped, 92.66% total coverage (90% required).
- `cd frontend && npm run type-check` / `npm run lint` / `npm run build` → exit 0.
- `cd frontend && npm test` → exit 0, 149 passed across 8 files.
- `cd frontend && npm run test:e2e` → exit 0, 10 Playwright Chromium tests passed.
- `python scripts/smoke_full_stack.py` → exit 0, 11 checks over loopback sockets.
- `python scripts/check_repository_hygiene.py` → exit 0, 22 required files and 319 tracked files scanned.

Remote GitHub Actions results are recorded separately in `docs/DEVELOPMENT_LOG.md`; a local green run is not evidence about CI. ADR-0051's counts (1,344 backend, 147 frontend, 10 Playwright) remain a historical snapshot of that milestone and are not edited here.
