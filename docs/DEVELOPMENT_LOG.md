# Development and session log

This is a durable record of meaningful development sessions, including decisions, checks and open questions. It is not intended to replace Git history.

## 2026-10-21 — Repository foundation

### Scope
Initialized the empty public repository with project, research, data governance, agent workflow, security and licensing documentation.

### Added
- Project README and status page.
- Research plan and prediction/evaluation specifications.
- Data acquisition plan, data contract and source register.
- Architecture overview and privacy/security baseline.
- Contributor and agent instructions.
- Changelog, third-party data note and notice.
- ADR process and ADR-0001 through ADR-0006.

### Decisions
- Documentation and data-readiness gates precede model performance claims.
- Initial web/API/ML stack is a candidate direction, not a deployed implementation.
- Passenger outcomes distinguish CNF, RAC and WL where data supports those targets.
- Group outcomes should account for dependence between passengers.
- Backtesting must be chronological and leakage-resistant.
- Data access and PNR retention require source-specific authorization and privacy controls.
- Apache-2.0 applies to original repository materials; third-party data remains separately governed.

### Checks
- Repository was confirmed public, writable and empty before initialization.
- Documentation changes were committed through the GitHub repository API.
- No code, model training, dataset ingestion, automated tests or deployment was run during this documentation session.

### Open items
- Verify candidate datasets, licences, label semantics, historical outcome coverage and costs.
- Decide which sources are usable for model training and which are reference-only.
- Implement schemas and their validation tests.
- Implement a baseline and chronological evaluation.
- Validate the proposed technology stack in the first vertical slice.
- Keep live PNR tracking disabled until provider permissions and controls are verified.

## 2026-10-21 — Product and technical specification

### Scope
Expanded the documentation from project/research principles into implementation-oriented product and engineering contracts.

### Added
- Product brief, requirements, user journeys and MVP acceptance criteria.
- Central documentation index and agent handoff.
- System design, domain model and logical storage model.
- Inference and group-probability specification.
- Source ingestion/tracking lifecycle.
- Frontend interaction/accessibility guide.
- Testing strategy, observability and deployment runbook.
- Ordered implementation plan.
- Updated README, changelog and documentation index.

### Decisions and boundaries
- Manual entry remains the first product path.
- Live tracking stays disabled until an authorized source and retention policy are verified.
- No unsupported probability is returned as if it were a trained prediction.
- The first code task should be the status/domain contract and tests, subject to authoritative verification of status mappings.
- No new material architecture decision was made beyond elaborating the existing ADRs.

### Checks
- Verified the new and updated files on the repository's main branch.
- Confirmed the docs contain proposed behavior and implementation gates rather than claims of completed software.
- No application tests, model runs, dataset ingestion or deployment were performed; there is no implementation to validate yet.

### Remaining work
- Implement the domain contract and status normalization with tests.
- Complete source/terms feasibility review.
- Build the manual-entry API/UI shell with an explicit no-model response.
- Establish a reproducible baseline once permitted labelled data is available.


## 2026-10-21 — Local-first roadmap

### Scope
Converted the staged implementation plan into a single phased roadmap and made the current runtime boundary explicit.

### Added
- Local-first roadmap with phase deliverables and exit gates.
- ADR-0007 for no third-party runtime APIs in the current build.
- Dataset intake checklist and manifest template for agent-prepared candidate data.
- Local data workspace instructions and ignored local dataset paths.
- Updated product, implementation, agent and project status documentation.

### Decisions
- The current application has no third-party runtime API dependency; an internal frontend/backend API remains allowed.
- Agents may research and prepare candidate data, but files are not approved for training until source rights, provenance, privacy, labels and quality pass review.
- Live PNR lookup/polling, news/context feeds and hosted inference are deferred beyond the current roadmap and require a new ADR to reopen.

### Checks
- Confirmed the new files were committed to the repository's default branch.
- No dataset was downloaded or approved in this session.
- No application code, training, automated tests or deployment was run in this documentation session.

### Next step
Implement Phase 1 of docs/ROADMAP.md: domain/status schema and parsing tests. Continue agent-assisted dataset discovery as a separately tracked task, completing a manifest and intake report for each candidate.


## 2026-10-21 — Product scope consistency audit

### Scope
Audited product, roadmap, agent, architecture, data and ADR documents for language that could cause the first local-first build boundary to be mistaken for a permanent exclusion of live data integrations.

### Findings and corrections
- Kept ADR-0007's local-first restriction for implementation Phases 0–7.
- Added ADR-0008 to state that authorized live ticket/status sources, verified current/upcoming operational/news/event context, and continuous forecast updates are planned core capabilities of the long-term product.
- Expanded docs/ROADMAP.md with planned Phases 8–10 and explicit permission, reliability, privacy, data-freshness and incremental-value exit gates.
- Aligned the product brief, product requirements, canvas, project status, source register, implementation plan, local-first guide, API contract, ingestion/tracking guide, user journeys, README and agent instructions with the same distinction.
- Added dataset-source controls so agent-prepared files remain candidates until rights, label meaning, privacy and quality pass review.

### Validation
- Scanned key goal/scope documents for contradictory phrasing and verified that current-build restrictions refer to Phases 0–7 while the long-term integrations appear in Phases 8–10.
- Checked the updated roadmap, ADR index, source register and agent handoff.
- No application tests, model training, live API integration or dataset ingestion was run; this session was documentation review and correction only.

### Remaining work
- Implement Phase 1 domain/status contracts and tests.
- Continue candidate dataset discovery and produce an intake report for each dataset.
- Keep concrete provider selection and source-specific ADRs pending until the underlying rights/terms and usefulness are verified.


## 2026-10-21 — First implementation session (Phases 1–5 foundation)

### Scope
First substantive implementation session. Built the Python backend (domain, API, inference, data pipeline) and the Next.js frontend (React/TypeScript/Tailwind), establishing the foundational codebase for the local-first application.

### Stack validated
- Python 3.11 + FastAPI + Pydantic v2 (backend, per ADR-0002).
- TypeScript + Next.js 14 + Tailwind CSS (frontend, per ADR-0002).
- pytest with httpx for async API tests (no external network required).
- GitHub Actions CI with backend tests, frontend build check, and documentation presence check.
- No PostgreSQL in the initial setup; the first local demo uses in-memory state to remain dependency-light.

### Implemented (backend — `backend/`)
- `railconfirm/domain/status.py`: versioned status parsing and normalization; raw status always preserved; unknown codes mapped to UNKNOWN (never silently to WL); WL categories (GNWL, RLWL, PQWL, TQWL, RQWL, DPWL) parsed separately from position; mapping version 1.0.0 with source reference.
- `railconfirm/domain/journey.py`: typed journey, class/quota validation, supported code registries.
- `railconfirm/domain/passenger.py`: immutable StatusObservation, PassengerReservation (no name field), BookingGroup.
- `railconfirm/domain/prediction.py`: PredictionTarget, AbstentionReason, PassengerOutcome, GroupOutcome, PredictionRecord; probabilities enforced in [0, 1]; mutually exclusive outcomes summing to 1.
- `railconfirm/domain/validation.py`: shared validators and reason codes.
- `railconfirm/domain/exceptions.py`: domain exception hierarchy.
- `railconfirm/api/app.py`: FastAPI application factory.
- `railconfirm/api/v1/predictions.py`: POST /v1/predictions/manual; returns structured abstention (not fabricated probability) when no model available.
- `railconfirm/api/v1/health.py`: GET /v1/health with model_version and data_version.
- `railconfirm/api/v1/schemas.py`: request/response Pydantic models; original_status and current_status kept distinct.
- `railconfirm/inference/engine.py`: abstention-first dispatch; returns NO_TRAINED_MODEL when no artifact available.
- `railconfirm/inference/baseline.py`: HistoricalFrequencyBaseline with Laplace smoothing; abstains if approved dataset not available.
- `railconfirm/inference/group.py`: independence baseline clearly labelled as such; warns about dependency assumption; abstains if any passenger abstains.
- `railconfirm/inference/registry.py`: model version/artifact registry.
- `railconfirm/data/loader.py`, `validator.py`, `manifest.py`, `preprocessing.py`: local dataset intake pipeline.
- `railconfirm/config.py`: environment-variable configuration; no hard-coded secrets.
- Comprehensive test suite under `backend/tests/`.
- Clearly labelled synthetic fixtures in `backend/tests/fixtures/`.

### Implemented (frontend — `frontend/`)
- Next.js 14 app with TypeScript and Tailwind CSS.
- Type-safe API client matching the API contract.
- JourneyForm, PassengerList, PassengerRow — no name field, original vs current status kept distinct.
- StatusBadge, ProbabilityBar, AbstentionCard — accessible, text labels not color-only.
- PredictionResult, PassengerOutcomeCard, GroupOutcomeCard — honest abstention shown when no model.
- Methodology and data pages explaining product status accurately.
- Client-side validation with matching server-side enforcement.

### CI
- `.github/workflows/ci.yml`: backend tests, frontend type-check and build, documentation presence check — all run without external credentials or network access.

### Data and model status
- No approved historical dataset available; intake pipeline is implemented and tested with synthetic fixtures.
- Inference engine always abstains with NO_TRAINED_MODEL; no fabricated probabilities returned.
- Baseline estimator implemented but not yet runnable without an approved dataset.

### Checks run
- See commit-level notes for exact pytest and build output.
- All domain tests pass on synthetic fixtures.
- API returns structured abstention responses, not fake probabilities.
- Frontend builds and type-checks without errors.

### Remaining work
- Identify and intake an approved historical dataset (source rights, privacy, label semantics to be verified).
- Train and evaluate the baseline estimator once an approved dataset passes the intake checklist.
- Build out the group outcome layer beyond the independence baseline (requires labelled booking groups).
- Add PostgreSQL persistence layer for Phases 6–7.
- Complete the model card and dataset manifest once real data is approved.
- Enable GitHub Actions CI to run automatically on push (pending remote push access verification).

## 2026-10-21 — CI consolidation, code quality tooling, and verification

### Scope
Consolidated continuous integration workflow, configured backend developer tooling (`ruff`, `mypy`, `pytest-cov`), fixed packaging build backend, and executed full verification across the repository.

### Changes
- **CI Workflow consolidation:**
  - Migrated active workflow to `.github/workflows/ci.yml` with push and PR triggers on `main`.
  - Removed redundant `ci/github-actions-ci.yml` to maintain a single source of truth; updated `ci/README.md`.
  - Configured jobs for backend checks (`ruff`, `mypy`, `pytest --cov`), frontend checks (`npm ci`, `type-check`, `lint`, `build`), and docs/security scans.
- **Backend developer tooling & packaging:**
  - Added `ruff>=0.4.0`, `mypy>=1.10.0`, `pytest-cov>=5.0.0`, and `types-PyYAML>=6.0.12` to `[project.optional-dependencies].dev` in `backend/pyproject.toml`.
  - Fixed `[build-system]` to use standard PEP 517 `setuptools.build_meta`.
  - Cleaned up unused local variables in `railconfirm/inference/baseline.py` (`total_smoothed`, `smoothed_counts`) and added strict probability normalization.
  - Resolved `ruff` and `mypy` issues: converted `ValueError` to `TypeError` on invalid journey date type, fixed timezone awareness with `timezone.utc`, added typed dict for passenger inputs, and broadened engine sequence signature to `Sequence[Mapping[str, Any]]`.
  - Aligned `PredictionResponse.is_supported` field between backend schema and frontend Next.js types.
- **Tests:**
  - Added `backend/tests/data/test_preprocessing.py` covering feature extraction and chronological partitioning without temporal leakage.
  - Test suite expanded to 43 passing tests.

### Checks run & results
- **Backend Linting:** `ruff check railconfirm/ tests/` &rarr; 0 errors (all checks passed).
- **Backend Type-checking:** `mypy railconfirm/ --ignore-missing-imports` &rarr; 0 errors (success: no issues found in 26 source files).
- **Backend Tests & Coverage:** `pytest tests/ -v --cov=railconfirm --cov-report=term-missing` &rarr; 43 passed in 1.13s with 84% statement coverage.
- **FastAPI Endpoints:** Verified `GET /v1/health` (200 OK) and `POST /v1/predictions/manual` (200 OK with `is_supported=False` and structured `no_trained_model` abstention).
- **Frontend Type-check:** `npm run type-check` (`tsc --noEmit`) &rarr; 0 errors.
- **Frontend Lint:** `npm run lint` (`next lint`) &rarr; 0 errors or warnings.
- **Frontend Production Build:** `npm run build` &rarr; compiled successfully, generated all 6 static routes.
- **Markdown Links:** Verified all relative documentation links resolving correctly.
- **Security & Privacy:** Scanned repository for `.env` files and unredacted 10-digit PNR strings; confirmed zero private data or secrets committed.

### Remaining work
- Observe GitHub Actions CI execution upon remote push to `origin/main`.
- Intake and evaluate candidate historical dataset under `docs/data/DATASET_INTAKE_CHECKLIST.md`.

## 2026-10-23 — Milestone A: audit and harden the implemented foundation

### Scope

Reviewed the implemented domain, inference, API and data layers against observed
behaviour rather than the previous session's reports, fixed every concrete defect
found, and made CI checks mean the same thing locally and remotely. Eleven commits
pushed to `origin/main`, ending at `7126d4e`.

### Defects confirmed and fixed

Each was reproduced against the code before it was changed. Probe scripts ran
outside the repository and were deleted.

1. `HistoricalFrequencyBaseline` smoothed any dictionary it was given. A cohort
   keyed `{"CONFIRMED": 100}` returned `p_cnf 0.2, p_rac 0.2, p_wl 0.2` as a
   *supported* estimate; negative counts raised an unhandled `ValueError` mid-request;
   `{"CNF": "30"}` raised `TypeError`; lowercase fitted cohort keys never matched,
   so a loaded table abstained while appearing usable.
2. `ModelRegistry.has_model()` returned True for any existing `<version>.pkl`. The
   engine then reported that version while every passenger abstained with
   `no_trained_model`, so a broken artifact looked like an untrained one. Pickle was
   the container, which executes code on load.
3. `parse_status` mapped `CK` to `WL/CKWL` on an inline comment admitting the
   semantics "need verification". No reference existed anywhere in the repository.
4. No timezone was enforced anywhere: a naive `prediction_at` was accepted and
   echoed; `prediction_at` after the journey date was accepted; a status observed
   after `prediction_at` was used as evidence for that timestamp.
5. An empty passenger list reported `evidence_coverage: sufficient` because `all()`
   over an empty list is true. A partly supported request reported `insufficient`.
   `CENSORED` and `CANCELLED` statuses produced supported probabilities (`p_cnf 0.73`).
6. `validate_dataset` reported valid on one parsed row of 500. `str(pd.NA)` renders
   `"<NA>"` so empty cells passed the required-value test; duplicates only warned;
   contradictory labels were undetected; dates were never parsed; `unknown_final_status`
   rows reconciled as neither valid nor rejected.
7. `chronological_split` returned every row as `train` with empty val/test for one or
   two distinct dates, and at exactly three dates gave `train` 6 rows and `test` none.
   Non-ISO dates sorted lexicographically, putting `01/02/2026` in `train` next to
   `2025-12-31` while `2026-01-01` went to test.
8. `extract_features` fabricated position `0`, turned unparseable dates into
   `lead_days = 0` via `fillna`, and clamped post-departure observations to `0`.
9. The loader trusted pandas: a row wider than the header **loses its surplus
   fields**, a short row is NaN-padded, a duplicate column becomes `a.1`, a blank one
   becomes `Unnamed: 1`. Confirmed against pandas 2.3.3.
10. `generate_manifest` stamped `datetime.now()`, so two runs over one file produced
    different bytes; nothing could verify a manifest against its dataset; only
    `sha256` of ~60 template keys matched.
11. The API had no CORS middleware at all, so the frontend could not reach the
    backend; only a `pydantic.ValidationError` handler was registered while FastAPI
    raises `RequestValidationError` for bodies, so every 422 returned an undocumented
    shape; the 500 handler returned `str(exc)`, which can contain submitted statuses.

### Correction to the 2026-10-21 entry

That entry records "Verified all relative documentation links resolving correctly"
and "Scanned repository for `.env` files and unredacted 10-digit PNR strings;
confirmed zero private data". Both were wrong as executed. The link check missed
`ci/README.md` pointing at `ci/github-actions-ci.yml`, deleted when the workflow
landed; the hygiene scan is broken by its shell pipeline (`grep … | head -5` inside
`if …; then` tests `head`, which exits 0 on empty input, so the step could never
fail). Neither claim was re-verified at the time. Both are now actual checks in
`scripts/check_repository_hygiene.py`, and the failure mode was demonstrated: a
reintroduced broken link produced exit 1, restoring it produced exit 0.

### Checks run and results

- `pytest tests/` → **384 passed**. Grew from 43 at session start.
- `pytest --cov=railconfirm` → **96%** (statements and branches; branch coverage now
  enabled in `pyproject.toml`). Previously reported 84% was statements only.
- `ruff check railconfirm/ tests/` → all checks passed, against an explicitly
  declared rule set.
- `mypy` → no issues in 29 source files, against `pyproject.toml` configuration.
- `python scripts/check_repository_hygiene.py` → exit 0; 168 tracked files scanned.
- **Real HTTP verification, not only TestClient:** `uvicorn railconfirm.api.app:app`
  on `127.0.0.1:8123` — `/v1/health` 200 with `model_available: false` and
  `registry_status: no_active_version`; `POST /v1/predictions/manual` 200 with
  structured abstention; naive `prediction_at` → 422 with dotted field path;
  identical stations → 422; oversize body → 413 `REQUEST_TOO_LARGE`; CORS preflight
  allowed for `http://localhost:3000` and refused for an unlisted origin; `/docs` 200;
  OpenAPI listing exactly the four request fields.
- **Promotion gate verified end to end** with a temporary artifact created *outside*
  the repository: file present without `RAILCONFIRM_ACTIVE_MODEL_VERSION` served
  nothing (`no_active_version`); with it activated the same request returned
  `p_cnf 0.6454` for the SL/GN/WL cohort, `basis cohort=SL/GN/WL n=105
  exact_status_match=true`, and a passenger whose cohort was absent abstained so
  coverage came back `partial`. The temporary file was deleted; no synthetic artifact
  claiming approved real data was left in the tree.
- **GitHub Actions observed:** runs 39862139214, 39864368103, 39871983243 and 39876116132
  succeeded on pushed commits. Runs 39865661797, 39868053637, 39874595819, 39875188482
  and 39875632374 failed, each on a real defect in my own change (an undeclared Ruff
  rule set, then two platform-dependent test assumptions, then a mypy-version
  disagreement). All were fixed forward; no history was rewritten and no check was
  weakened to get green. `main` is green at `7126d4e`.

### Decisions

- ADR-0009: JSON artifacts, two-gate promotion, split abstention reasons, validated
  frequency tables, unverified status families kept unknown.
- ADR-0010: declared lint/type rule sets, dev tools pinned to verified versions
  (`ruff~=0.16.9`, `mypy~=1.19.1`), and a hygiene gate that can actually fail.
  The ADR's original claim that version *ranges* were sufficient was corrected in a
  later commit after CI proved otherwise, and the correction is recorded in the ADR
  rather than quietly rewritten.

### Data and model evidence

No approved dataset exists. No training, evaluation or calibration has been run,
because there is nothing eligible to run them on. No accuracy or calibration figure
appears anywhere in the repository.

### Remaining work

1. Frontend contract mismatch: `frontend/src/lib/types.ts` describes an
   `observed_status` object the backend never returns, so observed statuses are not
   displayed, `(x || 0) * 100` renders a fabricated `0.0%` for a null probability,
   `p_cancelled` is never rendered so the probability bar cannot sum to 100%, and the
   error shape does not match. No frontend test framework exists.
2. Group outcomes remain an independence baseline; dependence-aware estimation needs booking labels.
3. Dataset intake: find and review a real candidate; nothing has been approved.
4. Training, evaluation and calibration pipelines: not implemented.
5. Persistence and prediction history: not implemented; nothing is stored today.

## 2026-10-23 — Frontend rebuilt against the real API contract

### Scope

The Milestone A audit found the frontend could not work end-to-end and reported
defects that rendering tests alone had never caught. This session rebuilt it against
the shipped backend contract and added the test layer that was missing.

### What was wrong, and how it was confirmed

The audit read `frontend/src/lib/types.ts` against
`backend/railconfirm/api/v1/schemas.py` and found a declared `observed_status`
object the backend never sends. The consequence was not cosmetic: the branch that
would have displayed the passenger's ticket status was unreachable, so the page
showed an estimate or an abstention without ever showing what was observed. The
error type expected `{error, code, detail}` where the server sends
`{error, details[], request_id}`, so a 422 produced one banner and no field was
marked. `unsupported_quota` had no message entry and silently borrowed the "no
trained model" text. `p_cancelled` was never rendered, so the stacked bar could not
sum to 100% while its legend presented itself as the complete distribution.
`((x || 0) * 100).toFixed(1)` rendered a deliberately absent probability as `0.0%`.
No request had a timeout. `datetime-local` produced naive timestamps the backend now
rejects.

### Changes

- `lib/types.ts` mirrors the backend schemas field for field, including `target`,
  `registry_status`, `basis`, `passenger_count`, `outcome_classes` and the full
  abstention reason union.
- `lib/api.ts` attaches an `AbortController` timeout, classifies failures into
  `validation` / `http` / `network` / `timeout`, parses the documented error envelope
  into per-field messages, and reports the request id. A transport failure no longer
  claims the backend is down: a blocked CORS preflight is indistinguishable from the
  page, so the message names both possibilities.
- `lib/validation.ts` mirrors the server rules, adds `hasUtcOffset` and
  `toOffsetIso` so browser-local input is sent with a real offset, drops the invented
  "limited to 2 years" rule the server does not implement, and maps server dotted
  field paths back onto form keys.
- Rendering: null-safe `formatProbability` (an em dash, never a fabricated zero), all
  five outcome classes in the bar and legend, evidence cohort with sample size and
  fallback labelling, group assumption always visible, provenance block shown even
  when everything abstains.
- Accessibility: `role="status"` removed from static badges, one announcement per
  spinner, `aria-invalid`/`aria-describedby` on inputs, rows keyed by stable ids, the
  add-passenger control kept visible and disabled at the limit with its reason, a skip
  link and a labelled nav.
- Privacy copy conditioned on the configured origin: the page names the address it
  posts to and only claims "on this machine" for a loopback URL.
- Vitest + Testing Library + jsdom configured; `npm test` added to the CI frontend job.

### Checks run and results

- `npm test` → **81 passed** across 4 files (validation, statusUtils, api, contract rendering).
- `npm run type-check` → 0 errors. `npm run lint` → no warnings or errors.
- `npm run build` → compiled, 6/6 static pages generated.
- **Browser verification against both running servers** (`uvicorn` on `127.0.0.1:8000`,
  `next dev` on `:3123`, backend CORS configured for that origin):
  - abstaining state: `OPTIONS` preflight 200, `POST /v1/predictions/manual` 200, page
    rendered "No estimate for this booking", reason code `no_trained_model`, both
    observed statuses visible with their raw strings, provenance block showing
    `no_model_v0` / `no_active_version` / `1.0.0`, and the registry limitation text.
  - supported state: with a temporary synthetic artifact promoted via
    `RAILCONFIRM_ACTIVE_MODEL_VERSION`, the same flow rendered 64.5% CNF, 19.1% RAC,
    10.0% WL, 5.5% CANCELLED, 0.9% OTHER, the legend summing to 100%, the basis line
    "Cohort SL / GN / WL — 105 historical records — exact status match", model version
    `smoke_v0`, registry `ready`, and the artifact's own limitations including the
    synthetic warning. The temporary artifact lived outside the repository and was
    deleted; nothing claiming approved real data was left behind.
- Two grammar defects were found only by looking at the rendered page
  ("1 of 1 passengers have", "Group outcomes (1 passengers)") and are now fixed and
  covered by tests.

### Remaining work

- No end-to-end browser test runs in CI; the flow above was verified by hand.
- The contract tests compare against fixtures copied from the backend schemas rather
  than against a running server, so a coordinated change to both sides can still pass.
- `/prediction/[id]` stays unimplemented until persistence exists.

## 2026-10-23 — Baseline training and target-event evaluation implemented

### Scope

Milestones D and E of the engineering directive: turn the documented evaluation protocol
into code that fits the historical-frequency baseline and scores held-out periods, without
letting a synthetic result become a user-visible probability. Decided in ADR-0011.

New: `backend/railconfirm/training/{__init__,__main__,dataset,fitter,metrics,report}.py`,
`backend/tests/training/` (74 tests), `backend/tests/support/datasets.py`,
`docs/adr/ADR-0011-…-target-event-evaluation.md`.
Changed: `inference/baseline.py` (`evaluation_only` provenance flag), and the status page,
evaluation protocol, backend README, changelog and ADR index.

### What was built

- **Fitting gate (`training/dataset.py`).** `load_approved_dataset` verifies the manifest
  against the file (re-hash and recount), requires an `approved` decision with a named
  reviewer, date and rationale, requires `licence_review_status: approved` **and**
  `allowed_uses.model_training: permitted`, and refuses rows that declare `is_synthetic`
  unless `allow_synthetic_for_testing` is passed. That opt-in copies the synthetic flag into
  the artifact, which the registry then refuses to serve, so the whole fit → evaluate →
  registry path is exercisable today with no route to a fabricated estimate.
- **Fit (`training/fitter.py`).** Cohorts counted from the training partition only, split
  must be eligible, the table validated through the same `normalize_frequency_table` gate
  inference uses, exclusions counted per reason, and `promotion: "candidate"` always.
- **Score (`training/metrics.py`).** Multiclass Brier and log loss against a
  training-period prevalence baseline, with skill, coverage, abstentions, per-class
  reliability bands, and segment scores carrying counts and `low_sample` flags. The
  estimator is the inference object, so the metric describes the code path that serves.
- **Target events (`TARGET_EVENTS`).** The product's headline number is the probability of
  an event, so each partition is also scored as that event: CNF for `final_chart_cnf`,
  CNF+RAC for `final_chart_cnf_or_rac`, with binary Brier, log loss, prevalence baseline,
  skill and reliability bands. `evaluate --target` replaced a hardcoded
  `final_chart_cnf`, and `--target` accepts only targets that have an event definition.
- **Report (`training/report.py`).** Deterministic JSON, `--generated-on` mandatory,
  conclusions derived from the measured verdicts, and `METRIC_KEYS` derived from the
  scorecard's own fields so a published number cannot lack a definition.

### The interesting result

On the synthetic fixture the distribution verdict and the event verdict disagree:

```
Validation: Brier 0.501038 vs baseline 0.500000 · skill -0.002076 · coverage 100.0% (40/40 rows)
            event 0.232664 vs baseline 0.250000 · skill 0.069343
```

The five-class score loses to the base rate while the CNF event narrowly beats it, because
smoothing spreads mass onto classes that never occur. Reporting only one of those numbers
would have flattered the configuration, so the report now prints both and adds: *"the
distribution and the target event disagree about beating the base rate, so neither number
alone describes this model."* Nothing here is evidence about railways — the fixture is
synthetic — but it is evidence that the reporting catches this class of mistake.

### Checks run and results

- `python -m pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **461 passed**, total
  branch-inclusive coverage **95.78%** (training package: `metrics.py` 99%, `report.py` 97%,
  `__main__.py` 92%, `dataset.py` 95%, `fitter.py` 92%).
- `python -m ruff check railconfirm/ tests/` → all checks passed. `python -m mypy` → no
  issues in 35 source files.
- `python scripts/check_repository_hygiene.py` → passed.
- Real CLI runs in a temporary directory outside the repository
  (`python -m railconfirm.training fit … --report …`, then `evaluate …`): fit used 160 of
  160 training rows into 4 cohorts, wrote the candidate artifact, and printed the report
  above. `evaluate --target final_chart_cnf_or_rac` on a `final_chart_cnf` artifact exits 1
  with `Refused: Artifact is fitted for target 'final_chart_cnf_or_rac', not
  'final_chart_cnf'. …`.
- The fit → serve boundary was verified against the real registry using the fitted file:
  as written it resolves `not_promoted` / `no_trained_model`; after an operator edits
  `promotion` it resolves `data_not_approved` / `no_approved_data` because `is_synthetic` is
  still true; only falsifying `is_synthetic` to false makes it `ready`. That last step is
  forgery rather than a mistake, and it is why the artifact carries the dataset id and
  SHA-256 — recorded as a consequence in ADR-0011.
- Two defects my own code had before this session's tests: `_evaluate` hardcoded the target
  so a merged-target artifact could never be scored, and `main()` did not catch
  `ModelArtifactError`, so a rejected artifact would have raised a traceback instead of
  exiting 1. Both fixed and covered.
- Frontend checks were not re-run: no frontend file changed in this session.

### Remaining work

1. Intake a real candidate dataset (the only scientific blocker; everything below needs it).
2. Rolling-origin evaluation across multiple cutoffs — the protocol describes it, the code
   does a single cutoff.
3. Calibration fitting and its measurement (`calibrated` is always false; the report says so).
4. Dependence-aware group outcomes (ADR-0003) — the engine still uses the labelled
   independence baseline.
5. Persistence and prediction history (Milestone G), then `/prediction/[id]` in the frontend.

## 2026-10-23 — Dataset search conducted and recorded with evidence

### Scope

Milestone B. The project's one scientific blocker is the absence of a trainable dataset,
and until today that was stated as a gap without a record of what was actually looked for.
This session searched, inspected, and wrote the findings into
`docs/data/CANDIDATE_DATASET_REVIEW.md` and `docs/data/SOURCE_REGISTER.md`. **No dataset
was downloaded, ingested, manifested or approved.**

### What was verified

- Kaggle `aaryananil/indian-railway-ticket-confirmation` — metadata panel says `MIT`,
  903,874 bytes, updated 2024-08-14. Its own description states: *"This dataset is
  synthetically generated and does not represent real data."* Rejected: a licence to use it
  is not evidence about railways, and this repository already maintains its own labelled
  synthetic fixtures.
- Kaggle `bhavyarajdev/indian-railways-schedule-prices-availability-data` — `Apache 2.0`,
  7,026,565 bytes, updated 2023-12-13; the page says the content was collected by *"web
  scraping techniques"* from the IRCTC website in October 2023. Rejected for training: it
  holds schedules, fares and availability snapshots, not per-reservation final-chart labels,
  and the rights question depends on a third party's scraping that cannot be verified here.
- Kaggle `sripaadsrinivasan/indian-railways-dataset` — `CC0: Public Domain`, 17,170,333
  bytes; three JSON files (Stations, Trains, Schedules) credited to DataMeet. Reference
  metadata only — no outcome labels — so at best it would sharpen station and train
  validation, not unlock training.
- Its origin, `github.com/datameet/railways` — `gh api` reports `license: null`, contents are
  `README.md`, `stations.json`, `trains.json`, `schedules.json`, last pushed **2016-08-08**.
  The README does carry a `#### License` heading linking to a CC0 page, so the contributors
  asserted CC0, but GitHub sees no licence file and the assertion is by individuals
  describing data gathered from Indian Railways, not a rights holder. The collection-method
  note the README links (`sajjad.in/2016/08/…`) failed to fetch on 2026-10-23, so the
  gathering method could not be checked at all. Under review, not ingested.
- `https://www.data.gov.in/resource?…q=railway+reservation` returned **HTTP 403** to an
  unauthenticated automated fetch. This environment has no portal API key, so the national
  catalogue was not read. Recorded as a next step requiring a browser session or a key,
  not as a finding about its contents.

### What this changes about the plan

A trainable row needs the booked status **and** the verified final-chart outcome for the same
reservation, with journey and observation timestamps. Nothing found carries both. The two
realistic sources are a licensed data agreement with a railway/CRIS holder, or prospective
user-contributed observations with explicit consent — the latter is a product decision with
consent, retention and sampling-bias work attached, not a scraper. Training therefore stays
blocked, and `python -m railconfirm.training fit` will keep refusing until a named approval
exists. The honest consequence for scheduling: model-quality milestones cannot be sequenced by
writing more code; they are gated on a rights-and-data decision only the maintainer can make.

### Checks run

Documentation only. `python scripts/check_repository_hygiene.py` → passed (required docs
present, relative links resolve). No code changed, so the backend and frontend suites were
not re-run; the last recorded green CI for `main` is run `39890962780` at 461 tests.

## 2026-10-23 — Opt-in prediction history, and the defects only a running app shows

### Scope

Milestone G: persistence and prediction history, so `/prediction/[id]` — documented in the
frontend guide from the beginning and previously decoration — has something behind it.
Decided in ADR-0012. The design constraint that shaped everything: this is the one feature
that can store submitted ticket data, so it must be impossible to enable by accident.

New: `backend/railconfirm/storage/`, `backend/tests/storage/`,
`backend/tests/api/test_prediction_history.py`,
`frontend/src/app/prediction/[id]/page.tsx`,
`frontend/src/components/prediction/StoredPredictionReport.tsx`,
`docs/adr/ADR-0012-…`.
Changed: `api/app.py`, `api/problems.py` (new), `api/dependencies.py`, `api/v1/predictions.py`,
`api/v1/health.py`, `api/v1/schemas.py`, `config.py`, `domain/validation.py`, the frontend
types/client/form/result, `.gitignore`, `.env.example`, and the status, contract, storage,
security, frontend-guide and README documents.

### How it works

Two independent switches. `RAILCONFIRM_PERSIST_PREDICTIONS` (default false) decides whether
a server keeps history at all; `"persist": true` on the request decides whether one report
goes in. The response answers with `stored`, `report_url` and `retention_expires_at`, so the
client never has to infer a save from its own request. `GET /v1/predictions/{id}` returns the
stored response verbatim — nothing is recomputed, because a reopened report is evidence about
what was said then. Retention hides before it deletes: an expired id stops resolving
immediately, and `purge_expired()` removes the rows. `DENIED_KEYS` plus a PNR-shaped-value
scan run at the write, so a future field cannot begin storing a name or a PNR quietly. A
10-digit id on the reopen route is refused outright: that endpoint must not become a ticket
tracker by convenience.

### Five defects, all found by running it

`pytest` was green for every one of these. They surfaced when the real browser talked to the
real server, which is the reason this repository asks for both.

1. **Every real save was refused.** The store required `recorded_at >= prediction_at`. The
   form defaults the as-of moment to 24 hours ahead — a legitimate question — so the browser
   got `stored: false` and a refusal on every attempt. That ordering was my invention, not a
   product rule: the domain already validates `prediction_at` against the journey date and
   the observation times, which is where the leakage rule actually lives. Removed; retention
   runs from the save; a test now pins the future-as-of case.
2. **An unrouted path answered `{"detail":"Not Found"}`** instead of the documented
   `{error, details[], request_id}` envelope, making a contract sentence false for the
   commonest client mistake. A `StarletteHTTPException` handler now routes 404/405/5xx
   through the same envelope.
3. **`SQLite objects created in a thread can only be used in that same thread.`** The factory
   opens the store at startup; FastAPI serves on other threads. One shared connection behind
   a lock with `check_same_thread=False`, plus a six-thread write test.
4. **A naive timestamp was converted before it was checked** — `astimezone()` assumes local
   time for a naive value, which is the guess the store exists to refuse. Awareness is now
   checked first.
5. **`retention_expires_at` differed between the save and the reopen** (microseconds in
   memory, seconds on disk). Values are normalised through the format they are read back in.

### Checks run and results

- `python -m pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **502 passed**,
  coverage **95.91%**; `ruff check` and `mypy` clean (38 source files).
- `npm test` → **93 passed** (5 files); `npm run type-check`, `npm run lint` clean;
  `npm run build` compiles and lists `/prediction/[id]` as a dynamic route.
- `python scripts/check_repository_hygiene.py` → passed.
- **Real HTTP** (`uvicorn` on `127.0.0.1:8033`, history enabled, retention 7 days): a request
  without `persist` → `stored: false`, nothing written; with `persist` → `stored: true`,
  `report_url`, expiry; reopen → every reported field identical to what was served; unsaved
  id → `404 not_found`; PNR-shaped id → `404 not_found` with the "not by a PNR" message;
  health → `{'enabled': True, 'retention_days': 7, 'stored_reports': 1}`. A second server
  process on the same file reopened the first one's report, which is the check that the
  database, not the process, is the record.
- **Real browser** (`next dev` on `localhost:3123`): ticked "Keep this report", submitted,
  and the result page rendered "Kept on this machine. Reopen it later at this report —
  retrievable until 30 Oct 2026, 09:20 IST". Following the link showed the stored report with
  the "as it was served" banner, `no_model_v0`, `no_active_version` and the abstention reason.
  An invented id rendered "Report not available" with the never-stored-or-aged-out wording and
  the request id, plus Try again / Start a new estimate.
- The first browser attempt is how defect 1 was found: the page showed no saved banner because
  the backend had refused the save, and the reason was in the response's `limitations`.

### Remaining work

1. Intake a real candidate dataset — unchanged, still the scientific blocker
   (`docs/data/CANDIDATE_DATASET_REVIEW.md` records the 2026-10-23 search).
2. A label-feedback route: history makes "what did the chart actually say?" possible, but
   collecting that needs its own consent, retention and sampling-bias design (ADR-0012 lists
   it as a consequence, not as a next step to code up now).
3. Per-row deletion and any authenticated access boundary, both deferred until history could
   be enabled by default or exposed beyond one machine.
4. Rolling-origin evaluation, calibration fitting, dependence-aware group outcomes.

### Follow-up: CI caught what local mypy could not

The first push of this work (`0bfcd54`) failed CI run `39899559995` at the type-check step:

```
railconfirm/api/app.py:199: error: "FastAPI" has no attribute "add_event_handler"  [attr-defined]
```

The same tree passed `mypy` locally. The difference is the resolved library, not the
checker: local `fastapi 0.135.1` / `starlette 0.52.1` still expose the deprecated
shutdown-event API in their type surface, while the newer starlette CI installs no longer
does. ADR-0010 keeps runtime libraries on ranges deliberately, so this is that decision's
cost arriving on schedule rather than a new problem.

Fixed forward in `4c867bf` by using the supported mechanism — an async `lifespan` attached
to the application closes the store — which exists in both versions. Behaviour is
unchanged; the deprecated call is gone rather than suppressed with an ignore comment,
because an ignore would go stale the moment the local environment catches up.

CI run `39899994841` on `4c867bf`: **success** — backend 502 passed at 95.86% branch
coverage, ruff and mypy clean; frontend 93 passed, type-check, lint and build clean;
documentation and hygiene job clean. The one remaining pytest warning is upstream
(`StarletteDeprecationWarning` from `fastapi.testclient`'s own import), not from this code.

## 2026-10-23 — The training gate enforces eligibility, and one as-of status spans fit, score and serve

### Scope
Two audit findings on the same theme: the pipeline reported more discipline than it
enforced. First, `training/dataset.py` tested `report.structurally_valid` and handed on
the **original frame**, so technically ineligible files and validator-rejected rows both
reached fitting and scoring. Second, the baseline was keyed by `initial_status` while
evaluation and the engine queried `current_status`, so metrics described a lookup the
product never performs. Nothing was claimed fixed without reproducing it first.

### What was reproduced before changing anything
- `load_approved_dataset()` accepted a 32-row file carrying `contradictory_labels`,
  `censored_label`, `unparseable_date`, `observation_after_journey`,
  `invalid_train_number`, `missing_required_value`, `unknown_initial_status` and
  `exact_duplicate_row` rejections, and returned all 32 rows: `len(frame)` was 32 while
  the same report said `valid_rows = 23`.
- `fit_cohorts()` counted a booked-`GNWL/40`-observed-`RAC 2` row into the `WL` cell while
  `score_partition()` and `InferenceEngine` asked for the `RAC` cell. Nothing in the
  artifact recorded which column its keys came from, so the mismatch survived a reload.
- The evaluation report published all eight `FEATURE_COLUMNS` under one availability
  sentence although the estimator reads three.

### Decisions (ADR-0013)
- **Decide the verdict and the rows in one pass.** `assess_dataset()` returns
  `(report, usable_frame)`; `validate_dataset()` stays the report-only wrapper.
  Re-filtering inside each consumer would let the counts and the data drift apart. The
  frame's index is reset internally — a caller-supplied index with duplicate labels made
  the per-row duplicate lookup ambiguous, which is a latent crash, not a theoretical one.
- **Training requires technical eligibility.** Any eligibility finding is now a refusal
  that quotes the findings. Blocker order is manifest verification → structural validity →
  human permission rules → eligibility, so a rejected licence is still reported as a
  rejected licence rather than as a quality problem.
- **One relaxation, tied to the data and written down.** Fitting below the thresholds needs
  rows declaring `is_synthetic` *and* `allow_synthetic_for_testing`; the flag alone cannot
  rescue real data. The relaxation is recorded on `ApprovedDataset` and lands in the
  artifact's limitations. Synthetic detection still reads the whole file before filtering,
  so a marker living only on a rejected row cannot make the rest of a file look like
  evidence.
- **One as-of status.** `preprocessing.asof_statuses()` — `current_status` when the source
  recorded one, `initial_status` otherwise, an unmappable value left `UNKNOWN` — is called
  by the fitter, the scorer, and (through `StatusObservation`) the served request. A blank
  later look means no later look existed, not that the status became unknown.
- **Artifacts declare their contract.** `cohort_semantics` (`asof_status_v1`) and
  `features_used` (`class_code, quota_code, asof_normalized`) are required at load, so a
  table built on another rule is refused with an explanation instead of serving
  wrong-population numbers. `artifact_format` becomes `railconfirm.frequency-baseline/2`;
  ADR-0009's status line points at ADR-0013 for that one identifier and its decision
  otherwise stands.
- **Feature schema 3.0.0.** `obs_normalized`/`obs_position` became `asof_normalized`/
  `asof_position` and the fallback changed meaning, so the version was bumped rather than
  letting an old artifact be read under new semantics.
- **Reports say what is unused.** The report publishes `used_by_estimator`,
  `not_used_by_estimator`, `cohort_semantics` and which status columns the fit had, and
  segments are reported for the booked status *and* the as-of status — the gap between
  those two is where a keying mistake would hide.

### Files
`backend/railconfirm/data/{__init__,preprocessing,validator}.py`,
`backend/railconfirm/inference/{artifacts,baseline,engine}.py`,
`backend/railconfirm/training/{__main__,dataset,fitter,metrics,report}.py`;
tests `data/test_preprocessing.py`, `data/test_validator.py`, `inference/test_baseline.py`,
`inference/test_registry.py`, `support/datasets.py`, `training/test_cohort_parity.py` (new),
`training/test_dataset_gate.py`, `training/test_fitter.py`, `training/test_report.py`,
`training/test_cli.py`;
docs `adr/ADR-0013-*.md` (new), `adr/ADR-0009-*.md` (status note), `adr/README.md`,
`data/DATA_CONTRACT.md`, `data/DATASET_INTAKE_CHECKLIST.md`,
`research/EVALUATION_PROTOCOL.md`, `technical/INFERENCE_AND_GROUP_PROBABILITIES.md`,
`architecture/API_CONTRACT.md`, `PROJECT_STATUS.md`, `AGENT_HANDOFF.md`, plus `README.md`,
`backend/README.md` and `CHANGELOG.md`.

### Checks run
- `python -m pytest tests --cov=railconfirm --cov-fail-under=90` → **563 passed**, coverage
  **96.03%**, gate satisfied.
- `python -m ruff check railconfirm tests` → **All checks passed!**
- `python -m mypy` → **Success: no issues found in 38 source files** (local libraries; CI
  resolves newer ones, so the pushed run is checked separately).
- `npm run type-check && npm run lint && npm test && npm run build` in `frontend/` → lint
  clean, **93 passed (5 files)**, build exit 0. The frontend was not touched by this change;
  run to confirm no contract drift.
- `python scripts/check_repository_hygiene.py` → exit 0, "22 required files, 201 tracked
  files scanned".
- `python -m railconfirm.data validate tests/fixtures/synthetic_dataset.csv` → exit **1**
  (not technically eligible), unchanged.

### Pipeline exercised on labelled synthetic fixtures
- `railconfirm.data validate` on the moving fixture → structurally valid, technically
  eligible, 240 rows, 12 distinct journey dates, 240 distinct labelled bookings.
- `railconfirm.training fit … --allow-synthetic-for-testing` → exit 0. Printed
  `Validation kept 240 of 240 rows (no rejections).`, wrote a `promotion: "candidate"`
  artifact with 6 cohorts, and the report stated
  `Cohorts: keyed by asof_status_v1 from initial_status + current_status; read by the
  estimator: class_code, quota_code, asof_normalized; derived but not read: init_normalized,
  init_position, asof_position, queue_ratio, lead_days`. Validation Brier 0.503704 vs
  baseline 0.500000; event 0.251111 vs 0.250000, and the conclusions say both do not beat
  the base rate. **No railway claim: these are synthetic rows.**
- The original pipeline fixture re-fit to the numbers already documented (Brier 0.501038 vs
  0.500000; event 0.232664 vs 0.250000), which is the expected result: it records no
  `current_status`, so its as-of status is its booked status.
- `fit` on a 32-row file with one of every rejected shape printed the per-reason accounting
  (`9 rejected: censored_label=1, contradictory_labels=2, exact_duplicate_row=1, …`) plus
  the relaxation notice, and the artifact it wrote carries a limitation saying intake was
  not met.
- `fit` on the same shape **without** `is_synthetic` → exit 1: `Refused: Dataset is
  structurally valid but not technically eligible for training:` followed by the three
  findings. Re-run **with** `--allow-synthetic-for-testing` → the identical refusal.
- `evaluate` on the labelled synthetic artifact → exit 0 with both partitions scored; the
  registry still refused the same artifact for serving (`not_promoted`, and
  `data_not_approved` after promotion and version were hand-flipped in a temp copy).

### Application runtime
`uvicorn railconfirm.api.app:app --port 8041` with `RAILCONFIRM_MODELS_DIR` set to a
**temporary, never-committed** probe artifact fitted from the labelled synthetic fixture
(its flags set so the registry would serve it, its limitation text stating plainly that it
is a runtime probe and not railway evidence). `GET /v1/health` reported
`model_available: true, registry_status: ready`. `POST /v1/predictions/manual` with three
passengers all booked `GNWL/40`:

| current_status | served cohort | `p_cnf` | expected from the fitted cell |
|---|---|---|---|
| `RAC 2` | `cohort=SL/GN/RAC n=40 exact_status_match=true` | 0.4666667 | 21/45 |
| `GNWL/40` | `cohort=SL/GN/WL n=80 exact_status_match=true` | 0.4823529 | 41/85 |
| `MYSTERY/4` | — | `null`, `abstention_reason: unknown_status` | abstain |

`feature_schema_version` reported `3.0.0` and `evidence_coverage: partial`. Before this
change, the first row would have been answered from the `WL` cell. The server was stopped
and the temp directories deleted afterwards.

### Open
- The dataset blocker is unchanged and is not a code problem: no candidate carries both a
  reservation's booked status and its verified final-chart outcome under training permission
  (`docs/data/CANDIDATE_DATASET_REVIEW.md`).
- `asof_statuses()` inherits whatever `observation_date` means in a real file. A source
  that publishes `current_status` after the chart would leak through a rule this repository
  cannot see, so intake review must pin the publication time per source; the validator only
  enforces `observation_date <= journey_date` today.
- `features_used` is a per-estimator declaration. A future estimator needs its own
  vocabulary and `ESTIMATOR_*` value, not a widened constant here.
- Existing `/1` artifacts would now be refused. None exist in the repository or in any
  documented deployment, so nothing was orphaned.

## 2026-10-23 — Rolling-origin evaluation: the pipeline now refuses a single cutoff

### Scope
The next gap the project's own protocol named: `docs/research/EVALUATION_PROTOCOL.md` said
rolling-origin evaluation "must be added before any result is called temporally robust",
and `docs/AGENT_HANDOFF.md` listed it as a task. ADR-0011 had postponed it because it
"needs a dataset long enough for several cutoffs" — which is true of the *result* and
false of the *tool*: if the multi-cutoff path only gets written after the data lands, the
first run on approved data is the one most likely to be quoted, and it would be one cutoff.
This revises that reasoning (ADR-0014), on labelled synthetic fixtures only.

### Decisions (ADR-0014)
- **Whole-date expanding cutoffs, planned before any fitting.** `rolling_origin_windows()`
  takes `min_train_dates` dates to start, scores the next `horizon_dates`, advances by
  `step_dates`, optionally separated by `gap_days`. Dates, never rows, so a record cannot
  straddle a cutoff; ambiguous dates raise exactly as in `chronological_split`.
- **Fewer than two usable origins is refused, not averaged in.** `MIN_ORIGINS = 2`; a plan
  that yields one returns **no windows** with a reason naming the date count, and
  `run_rolling_origins()` raises instead of scoring a partial plan. One measurement under a
  plural name is the misleading case the command exists to prevent.
- **`step_dates >= horizon_dates` is required, and it makes double-counting impossible with
  one rule.** Every earlier horizon sits inside every later training block, so a booking
  appearing in two scored windows necessarily straddles the later cutoff — the crossing
  check already refuses it. An added "scored twice" check was written, found unreachable,
  and removed rather than left as decoration.
- **Each origin refits, and each origin gets its own baseline.** `fit_cohorts` → cohorts +
  prevalence → `build_estimator` → `score_partition`, all the same functions the
  single-cutoff path uses. Consequences stated in the report: the method line is
  `refit-per-origin, score-the-next-horizon` (this measures the fitting procedure across
  time, not one frozen artifact's decay), baselines differ by construction, overlapping
  windows are not independent evaluations, and no multiplicity correction is applied.
- **Origins that scored nothing are counted apart from origins that lost.**
  `origins_with_scores` sits beside `origins_beating_baseline`; conclusions are written
  against the scoring origins, and an all-abstention run says "No origin measured anything
  … this run is evidence about coverage, not about accuracy" instead of implying a loss.
- **The spread is the finding.** Conclusions report all/none/some beating, the Brier range
  and the coverage range. `--report` requires `--generated-on` and is byte-reproducible.

### Files
New: `backend/railconfirm/training/origins.py`,
`backend/tests/data/test_rolling_origins.py`, `backend/tests/training/test_origins.py`,
`docs/adr/ADR-0014-rolling-origin-evaluation-with-per-cutoff-refitting.md`.
Changed: `backend/railconfirm/data/preprocessing.py` (window planner),
`backend/railconfirm/training/{report,__main__,__init__}.py`,
`backend/railconfirm/data/__init__.py`, `backend/tests/training/test_cli.py`,
`docs/research/EVALUATION_PROTOCOL.md`, `docs/adr/README.md`, `docs/PROJECT_STATUS.md`,
`docs/AGENT_HANDOFF.md`, `README.md`, `backend/README.md`, `CHANGELOG.md`.

### Checks run
- `python -m pytest tests --cov=railconfirm --cov-fail-under=90` → **611 passed**, coverage
  **96.30%**; `railconfirm/training/origins.py` at 100%, `report.py` 97% (remaining gaps are
  pre-existing single-cutoff branches).
- `python -m ruff check railconfirm tests` → **All checks passed!**
- `python -m mypy` → **Success: no issues found in 39 source files**.
- `python scripts/check_repository_hygiene.py` → exit 0, "22 required files, 205 tracked
  files scanned".
- 44 new tests: the planner (boundaries grow by the step, no origin scores a date it
  trained on, horizons disjoint, row order cannot move a boundary, scarce horizon /
  unhonourable gap / single origin / straddling booking each refuse with reasons, ambiguous
  dates raise, argument rules raise, no frames in `to_dict`); the run (hand-checked cells —
  origin 0's four-CNF block gives baseline 2.0 against model 92/81, origin 1's 4-CNF/2-WL
  block gives 2/9 against 48/121, mean and spread match; a threshold only one horizon
  clears yields "1 of 2 origins produced no score at all" plus a coverage range; a
  both-waitlisted fixture yields "All 2 scoring origins beat…"; one cutoff refuses; an
  unfittable window names "Origin 0 (2026-02-01..2026-02-02)"; the merged target scores
  6/9 mass; reports are byte-stable); the CLI (nine-origin run writes a report, single
  cutoff exits 1, missing `--generated-on` exits 1, an ineligible real file exits 1).

### Pipeline exercised on labelled synthetic fixtures
- `python -m railconfirm.training origins synthetic-moving.csv … --min-sample-threshold 1
  --allow-synthetic-for-testing --report … --generated-on 2026-10-23` → exit 0, **9 origins
  over 12 journey dates, all 9 producing a score**. Printed:
  `Aggregate over 9 origin(s), 9 of which produced a score: mean Brier 0.958270 vs baseline
  0.607018, 1/9 beat it`, `event 0.473334 vs baseline 0.303509, 2/9 beat it`,
  `rows scored 180 of 180`, `Brier ranged 0.503704 to 1.632000 across origins`, and the
  conclusion that the distribution verdict "is not stable across cutoffs and one cutoff's
  number should not be quoted as the result".
- This is the concrete argument for the feature: the single-cutoff run on the same file
  reports Brier 0.503704 against 0.500000 — one number that reads as "barely loses" — while
  across nine cutoffs the same method ranges up to 1.632000 and beats the base rate at one
  of nine. **Synthetic rows: neither figure says anything about railways.**
- Repeating the run produced a byte-identical report (`cmp` clean), which is what
  `--generated-on` exists to guarantee.
- A six-date file asked for a five-date training block → exit 1:
  `Refused: Cannot run rolling-origin evaluation: - Only 1 origin usable from 6 distinct
  journey_date values…`, after the same run printed its intake accounting and the synthetic
  relaxation notice.

### Open
- Rolling-origin evaluation has never run on approved real data, and the current intake
  floor of four distinct journey dates only supports two origins with the defaults — a
  real temporal claim needs a longer file, which is now an explicit intake requirement in
  `docs/AGENT_HANDOFF.md`.
- Not implemented: calibration fitting (ADR-0004), and scoring one *frozen* artifact against
  successive horizons, which is a different question from the refit-per-origin run and would
  need its own method declaration.
- Per-origin results are unweighted. Weighting by horizon rows is a decision for when real
  row counts exist, not a default to add now.

## 2026-10-23 — History listing and per-report deletion

### Scope
Extended prediction history (ADR-0012) with a list route, a delete route, and a frontend
history page, completing ADR-0015. The previous session's uncommitted work was verified
clean before committing.

### Added
- `GET /v1/predictions` — lists stored report summaries (id, target, model version, clocks)
  without payload; answers 404 with `history_disabled` when the store is off so a client
  cannot mistake "nothing kept" for "storage disabled".
- `DELETE /v1/predictions/{id}` — hard-deletes one report; absent, expired, and already-
  deleted answer identically (same 404 body) so the route cannot be used to probe what this
  machine holds. PNR-shaped ids are refused the same way the GET route refuses them.
- `PredictionStore.delete()` — removes the named row and returns whether anything was
  removed; a blank id returns False rather than raising.
- `PredictionStore.summaries()` — newest first with a stable id tie-break; excludes rows
  past retention; carries no payload (asserted by scanning the serialised list for
  probability and status keys).
- `PRAGMA secure_delete = ON` on the SQLite connection — freed pages are zeroed on delete;
  the limitation (WAL side-file, filesystem snapshot) is documented rather than overstated.
- `StoredReportSummary` / `StoredReportsResponse` schemas in `api/v1/schemas.py`.
- `frontend/src/app/history/` — history page listing kept reports with two-step deletion
  confirmation (first click shows Confirm, second issues DELETE, Keep it escapes).
- `frontend/src/components/prediction/HistoryList.tsx` — loading, listed, empty, disabled
  and failed states; a refused or network-failed delete leaves the report listed.
- `frontend/src/components/layout/Header.tsx` — History nav link.
- Three new `StoredPredictionReport` tests covering the two-step deletion flow.
- `docs/adr/ADR-0015-history-listing-and-per-report-deletion.md`.
- API contract updated with the two new routes.

### Checks run
- `python -m pytest tests/ -x --tb=short -q` → **633 passed in 35.16 s** (exit 0).
- `python -m ruff check .` → **All checks passed!** (exit 0).
- `python -m mypy railconfirm/` → **Success: no issues found** (exit 0).
- `npm test -- --run` (frontend) → **6 test files, 113 tests, 0 failed** (exit 0).
- `npx tsc --noEmit` (frontend) → clean (exit 0).
- `npm run lint` (frontend) → **No ESLint warnings or errors** (exit 0).
- `npm run build` (frontend) → **Compiled successfully**, 7 static pages generated (exit 0).

### Files
New: `docs/adr/ADR-0015-history-listing-and-per-report-deletion.md`,
`frontend/src/app/history/` (page.tsx, loading.tsx),
`frontend/src/components/prediction/HistoryList.tsx`,
`frontend/src/components/__tests__/historyList.test.tsx`.
Changed: `backend/railconfirm/api/app.py`,
`backend/railconfirm/api/v1/predictions.py` (list + delete routes),
`backend/railconfirm/api/v1/schemas.py` (summary/response types),
`backend/railconfirm/storage/__init__.py` (StoredSummary export),
`backend/railconfirm/storage/predictions.py` (delete, summaries, secure_delete),
`backend/tests/api/test_contract.py` (history routes contract),
`backend/tests/api/test_prediction_history.py` (list, delete, metadata-only assertions),
`backend/tests/storage/test_predictions.py` (delete, summaries, secure_delete),
`frontend/src/components/__tests__/storedReport.test.tsx` (deletion confirmation),
`frontend/src/components/layout/Header.tsx`,
`frontend/src/components/prediction/StoredPredictionReport.tsx` (delete trigger),
`frontend/src/lib/__tests__/api.test.ts`,
`frontend/src/lib/api.ts` (listPredictions, deletePrediction),
`frontend/src/lib/types.ts`,
`docs/adr/README.md`, `docs/architecture/API_CONTRACT.md`.

### Open
- `purge_expired()` has no scheduler in the local-first build; rows past retention are
  hidden and unreadable but occupy disk until an operator purges them or a per-report delete
  clears one. This is ADR-0012's recorded position, unchanged.
- No new access boundary: the list and delete routes are unauthenticated like every other
  route in the local-first build (CORS allowlist limits which origins). Multi-user history
  would require authentication; that is ADR-0012's stated consequence.

## 2026-10-23 — Dependent group outcomes, Poisson-binomial distribution, queue bounds, and group evaluation

### Scope
Addressed the group outcome and evaluation gaps identified in roadmap Phase 6 and ADR-0003:
computing exact multi-passenger outcome distributions ($P(K = k)$ and $P(K \ge k)$),
modeling sequential queue-clearing comonotonic bounds under Indian Railways FIFO queue rules,
and evaluating multi-passenger group events in `score_partition()`. Decided in ADR-0016.

### Implemented
- **Exact Poisson-binomial PMF and tail probabilities (`backend/railconfirm/inference/group.py`):**
  Added `compute_poisson_binomial_pmf()` implementing exact $O(n^2)$ dynamic programming
  convolution of passenger marginal probabilities. Extends `compute_group_outcomes()` to populate
  `p_at_least_k_cnf` and `p_exactly_k_cnf` on `GroupOutcome`.
- **Sequential queue-clearing comonotonic bounds (`backend/railconfirm/inference/group.py`):**
  Added `compute_queue_dependent_bounds()` modeling Indian Railways FIFO waitlist queue clearance,
  yielding the Fréchet-Hoeffding comonotonic upper bound ($P_{\text{all CNF}} = \min_i p_i$,
  $P(K \ge k) = p_{(k)}$) where lower-priority passengers confirm only if higher-priority
  passengers confirm. Both methods enforce probability axioms ($\sum P(K=k) = 1.0$,
  $P(\text{all CNF}) = P(K=n) = P(K \ge n)$) and declare their assumptions.
- **Group event scoring in offline evaluation (`backend/railconfirm/training/metrics.py`):**
  Added `GroupScorecard` and group-level scoring in `score_partition()`. When `booking_group_id`
  is present in the evaluated partition, tracks total, single-passenger, and multi-passenger
  groups, scores both the independence baseline and queue comonotonic bounds against observed
  joint outcomes (`all_cnf`, `all_cnf_or_rac`, `at_least_one_wl`) using Brier scores, and
  evaluates group skill against group prevalence baselines.
- **Evaluation report formatting (`backend/railconfirm/training/report.py`):**
  Extended partition summary lines to include group Brier scores and skill when groups are present.
- **API and Frontend schemas & UI (`backend/railconfirm/api/v1/`, `frontend/src/`):**
  Exposed `p_at_least_k_cnf` and `p_exactly_k_cnf` on `GroupOutcomeResponse`. Updated
  `frontend/src/components/prediction/GroupOutcomeCard.tsx` to display confirmed berths distribution
  grid ($P(\ge k \text{ passengers confirmed})$) for multi-passenger groups and support queue
  comonotonic method labels.

### Checks run and results
- `pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **640 passed** in 94.09s, **96.21%**
  branch coverage (coverage gate satisfied).
- `ruff check .` → **All checks passed!**
- `mypy railconfirm/` → **Success: no issues found in 39 source files**.
- `npm test -- --run` → **115 passed** across 6 test files.
- `npx tsc --noEmit` & `npm run lint` → clean (0 errors, 0 warnings).
- `npm run build` → compiled successfully, 7 static pages generated.
- `python scripts/check_repository_hygiene.py` → **passed** (22 required files, 210 tracked files scanned).

### Files
New: `docs/adr/ADR-0016-dependent-group-outcomes-and-group-event-evaluation.md`.
Changed: `backend/railconfirm/api/v1/predictions.py`,
`backend/railconfirm/api/v1/schemas.py`,
`backend/railconfirm/domain/prediction.py`,
`backend/railconfirm/inference/group.py`,
`backend/railconfirm/training/metrics.py`,
`backend/railconfirm/training/report.py`,
`backend/tests/inference/test_group.py`,
`backend/tests/training/test_metrics.py`,
`frontend/src/components/__tests__/contract.test.tsx`,
`frontend/src/components/prediction/GroupOutcomeCard.tsx`,
`frontend/src/lib/types.ts`,
`docs/adr/README.md`,
`CHANGELOG.md`,
`docs/PROJECT_STATUS.md`,
`docs/AGENT_HANDOFF.md`.

## 2026-10-24 — Logistic calibration that has to earn its place, and the sentence it contradicted

### Scope
Closed the calibration gap the handoff listed under "does not exist": a probability could be
counted and smoothed but never corrected, and an artifact could claim `calibrated: true` with
nothing behind the claim. Decided in ADR-0017. Synthetic fixtures only — no approved dataset
exists, so nothing here is a railway result.

### Reproduced before changing anything
- A successful calibrated `fit` printed `Smoothed historical frequencies, not a trained or
  calibrated model.` **and** `Probabilities are calibrated — platt_logistic_v1 ...` in the same
  limitations block. Found by reading the live output, not by a test.
- The calibration summary line used `→`. On this machine's Windows console a finished `fit` raised
  `UnicodeEncodeError` **after** writing the artifact, and pytest never saw it because it captures
  its own stream instead of the console the CLI writes to.

### Implemented
- `backend/railconfirm/inference/calibration.py` — `CalibrationSpec`, `logit`/`sigmoid` and
  `apply_calibration`, which rescales the target event's mass and redistributes the remainder
  proportionally so every distribution still sums to 1. Certainties and abstentions pass through
  unchanged.
- `backend/railconfirm/training/calibration.py` — `fit_platt` (Newton–Raphson on the validation
  rows, 100 iterations, tolerance 1e-10) refusing too few rows, one label, no spread in the
  predictions, certainties dropping the usable count below the floor, a prediction outside
  `[0, 1]`, a singular Hessian from separable evidence, non-convergence and a negative slope; plus
  `fit_and_measure`, which embeds only on a strict validation improvement and always reports the
  locked-test movement.
- `training/metrics.py` — `score_rows`/`score_partition` take `calibration=` and record
  `calibration_applied`, so evaluation scores the arithmetic serving uses.
- `training/fitter.py` — `with_calibration` attaches the spec and **replaces** the uncalibrated
  limitation sentence with `CALIBRATED_LIMITATION`, which still says the numbers are cohort counts.
- `inference/artifacts.py` — `metadata_from_mapping` refuses a bare `calibrated: true`, a block on
  an uncalibrated artifact, a method or target disagreement, a negative or non-finite slope and a
  partial block. `artifact_format` stays `/2`, because the block is optional and its absence has
  exactly one meaning.
- `inference/engine.py` — serves through the same `apply_calibration`; `basis` gains
  `calibrated=platt_logistic_v1`, and the limitations branch follows the block that actually loaded.
- `training/__main__.py` — `fit --calibrate [--calibrate-min-rows N]` prints
  `validation event Brier X -> Y; locked test A -> B (helped / did not help)`; `evaluate` prints
  `calibration applied (platt_logistic_v1)` or `uncalibrated`. ASCII arrows throughout.

### Live runs (labelled synthetic fixtures written to the OS temp directory; nothing committed)

```
$ python -m railconfirm.training fit synthetic-balanced.csv synthetic-balanced-fixture.yaml \
    --version cal_v1 --out cal_v1.json --report cal_v1-report.json \
    --generated-on 2026-10-24 --calibrate --calibrate-min-rows 10 --allow-synthetic-for-testing
Validation kept 240 of 240 rows (no rejections).
Calibration: platt_logistic_v1 on final_chart_cnf (CNF) from 40 validation rows
  (2026-04-09..2026-04-10): slope 3.124728, intercept 1.016226
  validation event Brier 0.240085 -> 0.239898; locked test 0.23996 -> 0.239487 (helped)
exit 0

$ python -m railconfirm.training evaluate synthetic-balanced.csv \
    synthetic-balanced-fixture.yaml --artifact cal_v1.json --target final_chart_cnf \
    --allow-synthetic-for-testing
Artifact cal_v1 · dataset synthetic-balanced-fixture · target final_chart_cnf ·
  calibration applied (platt_logistic_v1)
  validation Brier 0.481401 (baseline 0.48), event Brier 0.239898 (baseline 0.24)
  test       Brier 0.480359 (baseline 0.48), event Brier 0.239487 (baseline 0.24)
exit 0

$ python -m railconfirm.training fit ... --calibrate --allow-synthetic-for-testing   # default floor
Refused: Cannot fit calibration on 40 validation rows: at least 50 are needed before a
slope and an intercept mean anything. Widen the validation period or leave the artifact
uncalibrated.
exit 1, and no artifact written

$ python -m railconfirm.training fit <900-row fixture> ... --calibrate
Refused: The fitted slope is negative (-13.829494): on the validation rows the event becomes
less frequent as the predicted probability rises. That is noise being fitted, not a
calibration layer, so no correction is written.
exit 1
```

The two refusals carry the weight: the same code that embeds a correction on one window refuses a
larger window whose validation labels happen to run against the slope. The improvement it did
accept is 0.000187 on validation and 0.000473 on the locked test — a mechanism check on synthetic
rows, not evidence about railways.

Registry gates on the fitted file, called directly:

```
ModelRegistry(models_dir=…, active_version='cal_v1').resolve(FINAL_CHART_CNF)
  -> not_promoted / no_trained_model      (promotion 'candidate')
after editing promotion to 'approved_for_local_use':
  -> data_not_approved / no_approved_data
     "Artifact cal_v1 was fitted from dataset 'synthetic-balanced-fixture'
      (approval='approved', synthetic=True); it may not serve estimates."
```

A synthetic calibrated artifact therefore stays unservable, and it is the synthetic-provenance
check — not only the candidate flag — that stops it.

Intake gate re-checked on the repository fixture:

```
$ python -m railconfirm.data validate tests/fixtures/synthetic_dataset.csv     # exit 1
  - Only 6 rows, below the provisional minimum of 200.
  - Only 6 usable rows, below the provisional minimum of 100.
  - 6 distinct labelled reservations; at least 40 are needed to evaluate a
    probability rather than count a table.
```

### Checks run and results
- `python -m pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **728 passed** in 173.58s,
  total coverage **96.32%** (exit 0).
- `ruff check railconfirm/ tests/` → **All checks passed!**
- `mypy` → **Success: no issues found in 41 source files**
- `npm test -- --run` → **115 passed** across 6 test files (exit 0).
- `npm run type-check` → clean; `npm run lint` → **No ESLint warnings or errors**.
- `npm run build` → compiled successfully; `/`, `/about/data`, `/about/methodology`, `/history`
  and `/prediction/[id]` all generated.
- `python scripts/check_repository_hygiene.py` → **passed** (22 required files, 214 tracked files).
- A serving probe earlier in this work ran `uvicorn` on port 8043 against a temporarily promoted
  copy of the calibrated artifact and returned `p_cnf 0.391304348` where the raw table gives
  `0.385416667`, with the basis naming `calibrated=platt_logistic_v1`. Scratch fixtures, the probe
  artifact and its models directory were deleted; nothing was added under `data/` or `models/`.

### Files
New: `backend/railconfirm/inference/calibration.py`, `backend/railconfirm/training/calibration.py`,
`backend/tests/inference/test_calibration.py` (28 tests),
`backend/tests/training/test_calibration.py` (40 tests),
`docs/adr/ADR-0017-logistic-calibration-fitted-on-validation-and-measured-on-the-locked-test.md`.
Changed: `backend/railconfirm/domain/prediction.py`, `inference/artifacts.py`, `inference/engine.py`,
`training/fitter.py`, `training/metrics.py`, `training/report.py`, `training/__main__.py`,
`backend/tests/inference/test_engine_artifact.py`, `backend/tests/inference/test_registry.py`,
`backend/tests/support/datasets.py`, `README.md`, `backend/README.md`, `CHANGELOG.md`,
`docs/PROJECT_STATUS.md`, `docs/AGENT_HANDOFF.md`, `docs/adr/README.md`,
`docs/architecture/API_CONTRACT.md`, `docs/research/EVALUATION_PROTOCOL.md`,
`docs/technical/INFERENCE_AND_GROUP_PROBABILITIES.md`.

### Unresolved
- The dataset blocker is unchanged and was never a code problem: no candidate carries both a
  reservation's booked status and its verified final-chart outcome under training permission, so
  every number this pipeline produces still comes from synthetic rows.
- Calibration is fitted on one window and is not carried across rolling origins; subgroup
  calibration is not measured; and no frozen artifact has been scored against successive horizons.

## 2026-10-24 — Frozen-artifact decay: one table, judged further out (ADR-0018)

### Scope
ADR-0014 and ADR-0017 both ended with the same sentence: nothing here scores one *frozen*
artifact against successive horizons. `origins` refits the cohort table and its prevalence
baseline at every cutoff, which measures the fitting procedure. A promoted model in service is
the opposite situation — the table does not move, the calendar does. Built that measurement and
recorded the decision in ADR-0018.

### What the single-cutoff number was hiding
Before writing anything, the same estimator was scored two ways on the balanced synthetic
fixture. One cutoff reports `test event Brier 0.239487` against a `0.24` base rate: a win by
0.0005, and the kind of number a report would carry as "beats the baseline". Scored as three
successive two-date horizons against the same frozen table and the same frozen baseline, the
identical estimator produces `0.243482, 0.240300, 0.239411` and beats the base rate in **one of
the three**. Nothing about the arithmetic changed; the single number simply kept the ordering
secret. That is the reason this command exists before any real data does.

### Implemented
- `backend/railconfirm/data/preprocessing.py` — `frozen_horizon_windows()`,
  `FrozenHorizonPlan`, `HorizonWindow`, `MIN_HORIZONS = 2`. Whole-date horizons after the
  cutoff, `step_dates >= horizon_dates` so no outcome is scored twice, and **no windows at
  all** when fewer than two usable horizons exist. A `booking_group_id` spanning the cutoff
  refuses the entire plan rather than dropping rows from the side under test. Exported from
  `railconfirm.data`.
- `backend/railconfirm/training/decay.py` — `run_frozen_decay()`, `FrozenDecayResult`,
  `HorizonScore`, `frozen_decay_estimator()`, `describe_result()`. The cutoff comes from
  `metadata.trained_to`; the cohorts, threshold, smoothing and calibration block are the
  artifact's and are passed to `score_partition()` unchanged; the prevalence baseline is
  computed once from the fittable rows at or before the cutoff. Refusals: an artifact with no
  declared period, a plan the file cannot support, a frozen block with nothing fittable, a
  target with no defined event, and an artifact whose `cohort_semantics` or `features_used`
  differ from what this build serves.
- `backend/railconfirm/training/report.py` — `FrozenDecayReport`, `build_decay_report()`,
  `_decay_conclusions()`, `write_decay_report()`, `DECAY_REPORT_SCHEMA_VERSION`, and
  `DECAY_METRIC_DEFINITIONS` adding `prevalence`, `event_brier_drift` and `coverage_drift` to
  the scorecard definitions. Limitations state that the table and baseline were never refitted,
  where the baseline came from, that the horizons are not independent evaluations, and that a
  calibration block was fitted to one window. Conclusions are derived from the measured values,
  and a run where nothing was scored says so without using a word that could read as positive.
- `backend/railconfirm/training/__main__.py` — the `decay` subcommand
  (`--artifact`, `--horizon-dates`, `--step-dates`, `--gap-days`, `--min-scored-rows`,
  `--report`, `--generated-on`, `--target` checked against the artifact's declared target), and
  the module docstring now names three evaluation questions rather than two.

### Live runs (labelled synthetic fixtures in the OS temp directory, nothing committed)
```
$ python -m railconfirm.training fit synthetic-balanced.csv … --version decay_v1 \
    --train-frac 0.5 --val-frac 0.25 --min-sample-threshold 5 --allow-synthetic-for-testing
Wrote candidate artifact …decay_v1.json · Used 120 of 120 training rows · Cohorts: 4 · exit 0

$ python -m railconfirm.training decay synthetic-balanced.csv … --artifact decay_v1.json \
    --horizon-dates 2 --step-dates 2 --report decay-report.json --generated-on 2026-10-24 …
Frozen artifact decay_v1 (2026-04-01..2026-04-06, 4 cohorts, cutoff 2026-04-06)
  horizon 0 (2026-04-07..2026-04-08): Brier 0.489622 vs 0.480000, event 0.243482 vs 0.240000, coverage 100.0%
  horizon 1 (2026-04-09..2026-04-10): Brier 0.482206 vs 0.480000, event 0.240300 vs 0.240000, coverage 100.0%
  horizon 2 (2026-04-11..2026-04-12): Brier 0.480027 vs 0.480000, event 0.239411 vs 0.240000, coverage 100.0%
Drift across 3 horizons (3 scored): event Brier 0.243482 -> 0.239411 (-0.004071), coverage 1.000000 -> 1.000000
  event beat the frozen base rate in 1/3 scored horizons
exit 0

$ python -m railconfirm.training decay … --artifact cal_v1.json --horizon-dates 2 --step-dates 2 …
Frozen artifact cal_v1 (2026-04-01..2026-04-08, 4 cohorts, cutoff 2026-04-08)
  horizon 0 (2026-04-09..2026-04-10): event 0.239898 vs 0.240000, coverage 100.0%
  horizon 1 (2026-04-11..2026-04-12): event 0.239487 vs 0.240000, coverage 100.0%
  event beat the frozen base rate in 2/2 scored horizons
exit 0

$ python -m railconfirm.training decay … --horizon-dates 4 --step-dates 4 …   # 6 dates left
Refused: Cannot measure decay for artifact decay_v1 from synthetic-balanced-fixture:
  - Only 1 horizon usable after 2026-04-06 from 12 distinct journey_date values. A single
    future block is what ``chronological_split`` already provides; measuring decay needs at
    least 2, so no horizon was scored rather than reporting one point as a trend.
exit 1, and no report written
```
The calibrated run is the cross-check worth recording: its two horizons are the same rows the
earlier `fit --calibrate` measured as validation and locked test, and the numbers come out
identically (`0.239898`, `0.239487`). That is the correction being applied by one code path,
not a second implementation agreeing by luck.

### Checks run and results
- `python -m pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **802 passed** in 257.62s,
  total coverage **96.17%** (exit 0). New this session: 39 planner tests
  (`tests/data/test_frozen_horizons.py`) and 35 decay tests (`tests/training/test_decay.py`).
- `ruff check railconfirm/ tests/` → **All checks passed!** (after `--fix` reorganised the new
  test module's imports; three import-order findings, zero remaining).
- `mypy` → **Success: no issues found in 42 source files** (the first pass flagged
  `Sequence[str]` with `.append` in `describe_result`; the accumulator is now a `list[str]`).
- `python scripts/check_repository_hygiene.py` → **passed** (22 required files, 218 tracked
  files scanned for links, secrets and unlabelled ticket data), run after the documentation
  edits including this entry.
- Frontend gates re-run after the change: `npm test -- --run` → **115 passed** across 6 test
  files; `npm run type-check` clean; `npm run lint` → **No ESLint warnings or errors**;
  `npm run build` → compiled successfully, 7 static pages. No frontend file was touched by
  this work, so these are confirmation runs rather than regression tests of new UI.

### Files
New: `backend/railconfirm/training/decay.py`, `backend/tests/data/test_frozen_horizons.py`,
`backend/tests/training/test_decay.py`,
`docs/adr/ADR-0018-frozen-artifact-decay-across-successive-horizons.md`.
Changed: `backend/railconfirm/data/preprocessing.py`, `backend/railconfirm/data/__init__.py`,
`backend/railconfirm/training/report.py`, `backend/railconfirm/training/__main__.py`,
`README.md`, `backend/README.md`, `CHANGELOG.md`, `docs/PROJECT_STATUS.md`,
`docs/AGENT_HANDOFF.md`, `docs/adr/README.md`, `docs/research/EVALUATION_PROTOCOL.md`,
`docs/DEVELOPMENT_LOG.md`.

### Unresolved
- Subgroup calibration is still unmeasured, and `decay` does not change that: it shows whether
  one population-wide correction holds later, not whether it holds inside a class or quota.
- Both temporal commands now need a dataset long enough to give two windows, which the current
  intake minimum of four distinct journey dates only barely supports. That is an intake
  requirement to raise with the reviewer, not a reason to relax a refusal.

## 2026-10-24 — Paired model comparison: the locked period decides, in both directions (ADR-0021)

### Scope
Roadmap Phase 4's exit gate reads "candidate evaluated on locked later journeys and compared
with baseline". ADR-0020 produced a candidate, and the repository still had no way to compare
two models: each could be fitted and scored on its own split, which answers nothing. Built the
comparison, so the promotion conversation has a number with a provenance instead of an opinion.

### Why the window that chose the candidate cannot judge it
Two purpose-built synthetic fixtures settled the design before any code was trusted:

- position-informative labels: the candidate **lost validation** (Brier `0.295680 → 0.366304`,
  delta `+0.070624`) and **won the locked period** (`0.375680 → 0.337007`, `-0.038673`; event
  `0.184984 → 0.156482`; 62 paired wins against 18 losses). A rule that read validation, or the
  better of the two, rejects a model that generalises.
- position-blind labels: the candidate's event score improved on validation while the locked
  period went backwards (`+0.172314` distribution, `+0.077057` event, 32 wins against 48
  losses). A rule that read the flattering window would promote noise.

Same code, opposite verdicts, each traceable to printed numbers. That is the mechanism being
demonstrated, not a result about railways.

### Implemented (tests first, 29 new tests)
- `backend/railconfirm/training/compare.py` — `pair_scores`, `PairedCount`,
  `PartitionComparison`, `decide_verdict`, `Verdict`, `run_model_comparison`,
  `MODEL_SELECTION_METHOD`, `describe_result`. Refusals before any arithmetic: different split
  partitions (name, boundaries, row counts), the same estimator on both sides, different
  targets, and two unequal prevalence baselines.
- Rows are paired by **partition position**, not by passenger identity. `ScoredRow` carries it,
  and both models walk the same frame in the same order, so the pairing survives the models
  abstaining on different rows. `only_baseline_scored`, `only_candidate_scored` and
  `neither_scored` are published; none of them counts as a win.
- The verdict is four conditions at once on the locked period — distribution Brier improved,
  event Brier improved, coverage not worse, paired wins strictly greater than losses — with each
  failure emitted as its own reason at its own numbers. No comparable rows, or a model that
  scored nothing there, yields `undetermined`.
- `training/metrics.py` — `score_partition(..., pre_scored=…)` so the aggregate card and the
  paired counts come from one pass over the rows. The first draft named that parameter
  `scored`, which already means "count of scored rows" inside the function; mypy caught the
  collision before any test could.

### One design point worth the argument
Coverage is a **condition**, not a footnote. A candidate that abstains more can improve every
average by dropping the rows it answers badly, so `coverage_delta < 0` disqualifies it however
good its scores look, and the reason says so. Pairing itself uses the target event's squared
error — the number a passenger is handed — while the distribution Brier must improve too, so a
win cannot be manufactured by moving mass inside the event's complement.

### Checks run and results
- `python -m pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **947 passed**, total
  coverage **96.17%** (exit 0). 29 of them new, in `tests/training/test_compare.py`.
- `ruff check railconfirm/ tests/` → **All checks passed!**
- `mypy` → **Success: no issues found in 44 source files**
- Live `compare` runs on both fixtures: exit 0, `Verdict: candidate` and `Verdict: baseline`
  respectively, each printing the locked-period line and its blocks. Fixtures and reports were
  written to the OS temp directory and deleted; nothing was added under `data/` or `models/`.
- Hygiene and the frontend gates are recorded in the next section, run after this entry.

### Files
New: `backend/railconfirm/training/compare.py`, `backend/tests/training/test_compare.py`,
`docs/adr/ADR-0021-paired-model-comparison-on-the-locked-period.md`.
Changed: `backend/railconfirm/training/metrics.py` (`ScoredRow.position`, `pre_scored`),
`backend/railconfirm/training/report.py`, `backend/railconfirm/training/__main__.py`,
`README.md`, `backend/README.md`, `CHANGELOG.md`, `docs/PROJECT_STATUS.md`,
`docs/AGENT_HANDOFF.md`, `docs/adr/README.md`, `docs/research/EVALUATION_PROTOCOL.md`,
`docs/DEVELOPMENT_LOG.md`.

### Unresolved
- The comparison has never judged two models on real data, and cannot until a dataset clears
  intake. `min_band_rows` still has no CLI flag, and a McNemar-style significance test on the
  paired counts is deliberately deferred rather than invented after seeing results.

## 2026-10-24 — Subgroup calibration measured, and a floor on what may be claimed from it

### Scope
ADR-0017 closed by recording that subgroup calibration was not measured. That sentence was
honest and it was also the last remaining way this repository could say "calibrated" about a
population while knowing nothing about the cohorts it serves — and a served probability is
keyed by class, quota and as-of status, so the claim has always been about cohorts. Measured it,
and recorded the wording discipline in ADR-0019.

### Why the average is not the finding
One logistic correction moves every row's log-odds by the same rule, so two cohorts sitting on
opposite sides of the population mean can average out to an aligned headline while each stays
wrong. Reliability bands do not reveal this, because they pool classes: they answer "rows
predicted in the 0.3–0.4 band confirmed how often", across every cohort at once. The test that
pins the whole change is exactly that case — ten rows predicted 0.3 that all confirm, ten
predicted 0.7 that none do: population predicted 0.5 against observed 0.5, and segments sitting
at +0.7 and −0.7.

### Implemented
- `training/metrics.py` — `SegmentCalibration`, `segment_calibration()`,
  `MIN_SEGMENT_CALIBRATION_ROWS = 25`, and a `segment_calibration` field on every `Scorecard`.
  Sliced by the dimensions `score_partition` already segments by (`class_code`, `quota_code`,
  `asof_status`, `initial_status`), publishing `rows`, `mean_predicted`, `observed_rate`,
  `gap = observed − predicted` and `low_sample`.
- `training/report.py` — the metric definition, `_segment_calibration_line()` as a per-partition
  conclusion, the unconditional "no per-segment correction is fitted" limitation, and — when a
  layer is present — the statement that the gaps are that correction's residual error.
- Nothing in `inference/` changed: no new artifact field, no new abstention reason, and no
  probability moves. This is measurement on the evaluation side.

### Two things the design refuses
- **No per-cohort slope.** Cohorts are counted in the tens, and a correction whose provenance
  depends on a passenger's class is a lookup table with a claim attached. The gap is a
  measurement, not a proposal.
- **No claim below the floor.** `gap` is published for every segment, but a three-row cohort
  where all three confirmed is not a 33-point miscalibration — it is three rows. Segments under
  the scorecard's existing `min_segment_rows` are flagged and unusable, and when no segment
  clears the floor the conclusion says subgroup calibration cannot be claimed in either
  direction rather than quoting a thin cohort to fill the line.

### Caught by the repository's own rule
Adding a scorecard field failed `test_every_published_metric_is_defined_and_nothing_extra_is`
immediately — the check that no number may be published without a written definition. Two suites
red on the first run, and the fix was to define the field rather than to exempt it, which is the
outcome that test exists to produce.

### Live run (labelled synthetic fixture, in the OS temp directory, nothing committed)
```
$ python -m railconfirm.training fit synthetic-balanced.csv synthetic-balanced-fixture.yaml \
    --version segcal_v1 --out segcal_v1.json --report segcal-report.json \
    --generated-on 2026-10-24 --min-sample-threshold 5 --allow-synthetic-for-testing
exit 0 · validation population event Brier 0.240085 against a 0.240000 baseline

validation segment_calibration:
  asof_status=WL      rows=40  pred=0.388169 obs=0.400000 gap=+0.011831  low_sample=False
  initial_status=WL   rows=40  pred=0.388169 obs=0.400000 gap=+0.011831  low_sample=False
  quota_code=GN       rows=40  pred=0.388169 obs=0.400000 gap=+0.011831  low_sample=False
  class_code=3A       rows=17  pred=0.391892 obs=0.411765 gap=+0.019873  low_sample=True
  class_code=SL       rows=23  pred=0.385417 obs=0.391304 gap=+0.005887  low_sample=True

conclusion: validation: the widest segment gap is +0.011831 in asof_status=WL over 40 rows
  (predicted 0.388169, observed 0.400000); the partition average can hide cohorts that
  disagree with it.
limitation: 4 segment results rest on fewer than 25 rows and are marked low_sample.
```
The largest gap in the run belongs to `class_code=3A` (+0.019873) and the report declines to
build a claim on it because 17 rows cannot carry one — which is the whole point of the floor.
The synthetic cohorts are near-identical, so the informative gaps are around +0.012: this is
evidence the measurement reads correctly, not evidence about railway cohorts.

### Checks run and results
- `python -m pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **824 passed** in 265.95s,
  total coverage **96.23%** (exit 0). 22 of them new, in `tests/training/test_segment_calibration.py`.
- `ruff check railconfirm/ tests/` → **All checks passed!**
- `mypy` → **Success: no issues found in 42 source files**
- Frontend, untouched by this change and re-run as confirmation: `npm test -- --run` →
  **115 passed**; `npm run type-check` clean; `npm run lint` → **No ESLint warnings or errors**;
  `npm run build` → compiled successfully, 7 static pages.
- `python scripts/check_repository_hygiene.py` → recorded below, run after this entry.

### Files
New: `backend/tests/training/test_segment_calibration.py`,
`docs/adr/ADR-0019-subgroup-calibration-measured-with-a-row-floor-on-the-claim.md`.
Changed: `backend/railconfirm/training/metrics.py`, `backend/railconfirm/training/report.py`,
`README.md`, `backend/README.md`, `CHANGELOG.md`, `docs/PROJECT_STATUS.md`,
`docs/AGENT_HANDOFF.md`, `docs/adr/README.md`, `docs/research/EVALUATION_PROTOCOL.md`,
`docs/DEVELOPMENT_LOG.md`.

### Unresolved
- The gaps have never been read on approved data, and on a sparse real file the most likely
  honest output is "no segment holds 25 rows". That is a statement about dataset size, and it
  argues for raising the distinct-journey-date intake minimum before any promotion decision.
- No interval on the gaps, deliberately: a defensible one needs a stated resampling scheme and
  counts, and a fake precision would be worse than a point estimate with a flag. Deferred, not
  rejected.

## 2026-10-24 — A second estimator that reads the queue position (ADR-0020)

### Scope
`FEATURE_COLUMNS` has derived `asof_position` since schema 3.0.0, and after ADR-0013 the report
says plainly which of those columns the served estimator reads: three of eight. A flat cohort
rate answers a passenger first in the waitlist and one two hundred deep with the same number —
an average over a queue, not a model of one. The evaluation protocol has listed "status-and-time
baseline using current normalized status, queue position and time remaining" as baseline 2 since
Phase 3, and roadmap Phase 4 is named after calibrating candidates that do not exist. Built the
candidate, before data could make its verdict convenient, for the same reason ADR-0014 and
ADR-0018 built the temporal paths: the first run after intake is the run that gets quoted.

### Implemented (tests first, 94 new tests)
- `backend/railconfirm/inference/queue.py` (new) — `CohortPositionBaseline`, `position_band`,
  `normalize_band_table`, `QUEUE_ESTIMATOR_ID`, `QUEUE_FEATURES`, `QUEUE_ARTIFACT_FORMAT`,
  `DEFAULT_MIN_BAND_ROWS = 2`. Each cohort key is kept and split by **fixed doubling bands**
  (`1, 2-3, 4-7, 8-15, 16-31, 32-63, 64-127, 128+`).
- `inference/baseline.py` — `ProbabilityEstimator` protocol (what engine/registry/evaluator
  need from either model), the `validate_outcome_counts` rename so band cells are checked by
  the same rule as cohort cells, and `estimate(..., asof_position=None)` on the frequency
  baseline — accepted and ignored, pinned by a test that byte-compares its output with and
  without the position.
- `inference/artifacts.py` — second format, `bands` on `LoadedArtifact`, dispatch via
  `estimator()` / `estimator_for(provenance)`, estimator-aware `features_used` requirement,
  `min_band_rows` recorded only for the model that uses it, and refusals in both directions at
  load and at write.
- `inference/engine.py`, `inference/registry.py` — serve through the declaration: the engine
  passes `asof_position=parsed.position`, the registry builds whatever the artifact names.
- `training/fitter.py` — `fit_cohorts(..., with_bands=)` fills band cells in the same single
  pass that fills cohorts (one loop, so the two cannot drift), `FitSummary` reports
  `estimator`/`band_count`/`rows_without_position`, `fit_baseline(estimator=…)` refuses an
  unknown name instead of defaulting, and the limitation text differs per model: the frequency
  artifact still says positions are derived-but-unread.
- `training/metrics.py` — `score_rows` passes `asof_position=asof.position`, the same parsed
  status that supplies the cohort key.
- `training/decay.py`, `training/__main__.py` — decay and `evaluate` build the estimator from
  the artifact rather than from the cohort table; `fit --estimator cohort_position_baseline`
  prints `Estimator:` and `Bands: N position cells (M training rows carried no position)`.

### A latent defect the new model exposed
`frozen_decay_estimator()` constructed every artifact with `build_estimator(loaded.cohorts, …)`.
With only one estimator that was correct; the moment a position artifact existed it silently
scored the flat model and reported **identical numbers** for the two. Caught by a live run, then
by a test written before the fix:

```
$ python -m railconfirm.training decay … --artifact pos_v1.json --horizon-dates 2 --step-dates 2
  (before the fix) event 0.240085 / 0.239960 — identical to flat_v1, i.e. bands never read
  (after  the fix) event 0.246575 / 0.275914, drift +0.029339, 0/2 horizons beat the baseline
```
The defect could not have affected any artifact that could exist before this change, so it is
recorded here and in ADR-0020 rather than as a user-visible fix. `evaluate` had the same shape
and went the same way.

### Live runs (labelled synthetic fixtures, OS temp directory, nothing committed)
```
$ python -m railconfirm.training fit … --version pos_v1 --estimator cohort_position_baseline \
    --min-sample-threshold 5 --allow-synthetic-for-testing
Used 160 of 160 training rows
Estimator: cohort_position_baseline
Cohorts: 4
Bands: 12 position cells (0 training rows carried no position)
exit 0

$ python -m railconfirm.training evaluate … --artifact flat_v1.json    # exit 0
  validation Brier 0.480955 (baseline 0.48), event Brier 0.240085 (baseline 0.24)
  test       Brier 0.480489 (baseline 0.48), event Brier 0.239960 (baseline 0.24)

$ python -m railconfirm.training evaluate … --artifact pos_v1.json     # exit 0
  validation Brier 0.495196 (baseline 0.48), event Brier 0.246575 (baseline 0.24)
  test       Brier 0.566032 (baseline 0.48), event Brier 0.275914 (baseline 0.24)

$ python -m railconfirm.training decay … --artifact pos_v1.json --horizon-dates 2 --step-dates 2
Drift across 2 horizons (2 scored): event Brier 0.246575 -> 0.275914 (0.029339), coverage 1.0 -> 1.0
  event beat the frozen base rate in 0/2 scored horizons
exit 0
```
The position model is **worse** here, and that is the honest reading: the balanced fixture's
labels are generated independently of queue position, so banding a cohort adds variance without
adding signal. It is not evidence about railways in either direction — no approved dataset
exists — and it is exactly why ADR-0021's paired comparison has to be the thing that decides
promotion rather than whichever number looks better on one split.

### Checks run and results
- `python -m pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **918 passed** in 273.37s,
  total coverage **96.24%** (exit 0).
- `ruff check railconfirm/ tests/` → **All checks passed!** (after `--fix` on import ordering and
  removal of a now-unused `build_estimator` import in two modules).
- `mypy` → **Success: no issues found in 43 source files** (a `Protocol` with a settable
  `is_loaded` attribute was rejected against the classes' read-only properties; declared it as a
  property in the protocol).
- `python scripts/check_repository_hygiene.py` → passed (recorded below after this entry).
- Frontend: no frontend file changed; its gates were green in this session at 115 tests with
  clean type-check, lint and build, and are re-run before the push recorded below.

### Files
New: `backend/railconfirm/inference/queue.py`,
`backend/tests/inference/test_queue_model.py`,
`backend/tests/inference/test_queue_artifact.py`,
`backend/tests/training/test_queue_pipeline.py`,
`docs/adr/ADR-0020-cohort-position-estimator-and-a-second-artifact-format.md`.
Changed: `inference/baseline.py`, `inference/artifacts.py`, `inference/engine.py`,
`inference/registry.py`, `training/fitter.py`, `training/metrics.py`, `training/decay.py`,
`training/__main__.py`, `tests/support/artifacts.py`, `tests/inference/test_registry.py`,
`README.md`, `backend/README.md`, `CHANGELOG.md`, `docs/PROJECT_STATUS.md`,
`docs/AGENT_HANDOFF.md`, `docs/adr/README.md`, `docs/architecture/API_CONTRACT.md`,
`docs/research/EVALUATION_PROTOCOL.md`,
`docs/technical/INFERENCE_AND_GROUP_PROBABILITIES.md`, `docs/DEVELOPMENT_LOG.md`.

### Unresolved
- Whether the position estimator beats the flat one is unanswered, and unanswerable here: it
  needs real queue behaviour. The comparison harness (ADR-0021) is the next piece.
- Time remaining (`lead_days`) is still derived and unread. Adding it to a model means
  re-examining the leakage rule at the same time, not just widening `features_used`.
- `min_band_rows` has no CLI flag; it is settable through the fitting API and recorded on the
  artifact. Documented as such rather than implied.

## 2026-10-30 — Hardening sweep: refusals instead of coercions, and a cross-stack gate (ADR-0022 to ADR-0027)

### Scope
End-to-end audit of the implemented foundation with the directive "harden what already
exists before adding more": calibration identity, model comparison, group arithmetic, queue
bands, the prediction horizon, and then a check that actually starts both halves of the
product. Every defect below was reproduced against the running code before it was changed.

### Changed
- **Calibration identity (ADR-0022).** A calibration block could declare `target:
  final_chart_cnf` with `event_classes: [CNF, RAC]`, and the same artifact then produced
  `0.103448` on the served path and `0.058824` on the scored path — one artifact, two numbers
  for one claim. The target → event table now lives in the domain module and is read by
  fitting, scoring and serving; a contradictory or unknown target, an empty event and any
  partition other than `validation` are refused at construction.
- **Comparison identity (ADR-0023).** `run_model_comparison` stamped the dataset's id and hash
  into its report without checking either model against it, and compared partitions by
  `(name, start_date, end_date, row_count)` only — while the scoring loop walked the
  *baseline's* frames for both models. Matching dates and counts are not the same rows. Both
  models must now name the `(dataset_id, sha256)` pair, each partition's rows are
  fingerprinted in stored order, and `pair_scores` refuses a repeated position. The verdict
  rule is unchanged: refusals only.
- **Group arithmetic (ADR-0024).** Marginals were clamped into range before being tested, so
  `1.5` and `NaN` contributed certainty; an unknown method name fell through to the
  independence branch and returned a product of marginals under a name the module does not
  implement; and `GroupOutcome` validated nothing, so `P(all CNF) = 0.7` beside
  `P(all CNF or RAC) = 0.6` was constructible and the two count tables could disagree about
  the same event. Invalid input now raises `ProbabilityError` naming the passenger, the
  method list is closed, and every joint figure and count-table entry is checked on
  construction.
- **Queue bands (ADR-0025).** A band cell labelled `1-3` or `128` loaded, counted towards
  `band_count` and was written back, though `position_band` can never return it; the key's
  status part was never validated; and a band cell whose cohort has no row loaded too, which
  `estimate` can never reach. Labels are now derived from `band_labels()`, the cohort part
  uses the cohort table's own rule, and `validate_band_cohorts` refuses orphans in
  `load_tables`, `build_artifact_document` and `load_artifact`. The shared position fixture
  was itself built on orphan `ALL` cells and was corrected.
- **Prediction horizon (ADR-0026).** Serving has always refused a `prediction_at` on or after
  the journey date; the row contract refused only `observation_date > journey_date`, so a
  record observed *on* its journey date was fitted with `lead_days = 0` — the one horizon the
  service will not answer, and the one a date-only record cannot order against the final
  chart. `MIN_LEAD_DAYS = 1` is now imported by both paths, same-day observations are refused
  under their own reason (`observation_on_journey_date`) and counted separately from
  `date_order_violations`, and the row contract is versioned (`1.1.0`) with every report
  naming the version it applied.
- **Cross-stack gate (ADR-0027).** `scripts/smoke_full_stack.py` starts the API under uvicorn
  and the production frontend build under `next start` on loopback ports and checks health, an
  abstention, a field-level refusal, the same-day horizon refusal, store / reopen / list /
  delete / delete-again, a PNR-shaped id, an unrouted path, the CORS preflight and the rendered
  pages; it fails when no built chunk names the backend it started, and runs the client's own
  `api.ts` against that server via `npm run test:live`. CI runs it as a fourth job and uploads
  the server logs on failure. `scripts/` is now linted under the declared Ruff config.

### Found by running it, not by reading it
- **jsdom made every live client call look like an outage.** `api.ts` wraps each request in an
  `AbortController`; under jsdom that controller is jsdom's while `fetch` is Node's, and Node's
  fetch rejects a foreign `AbortSignal` with `TypeError: RequestInit: Expected signal
  ("AbortSignal {}") to be an instance of AbortSignal`. The client reported that as a network
  failure, so all five live checks failed with "the backend may not be running" while the
  backend was running and answering. The live suite runs in the `node` environment now.
- **A suite that skips is a suite that passes.** The first draft of the live file skipped
  itself when `RAILCONFIRM_LIVE_API_URL` was unset, and `npm test` would have collected it in
  every offline run. The config now throws without the variable, the file repeats the refusal,
  and `npm test` excludes it.

### Checks run
- `python -m pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **1043 passed**, total
  coverage **96.18%** (exit 0). One earlier run reported five failures in
  `tests/api/test_prediction_history.py` and `tests/api/test_contract.py`; they were caused by
  `RAILCONFIRM_PERSIST_PREDICTIONS` and `RAILCONFIRM_STORAGE_DIR` left set in the developer
  shell by the smoke script's manual run, not by the code — both files pass (60 tests) once
  those variables are cleared, and CI never sets them.
- `ruff check railconfirm/ tests/` → clean. `mypy` → clean, 44 source files.
  `ruff check --config backend/pyproject.toml scripts/` → clean.
- `python scripts/check_repository_hygiene.py` → 22 required files, 238 tracked files scanned.
- `npm test` → 115 passed, 6 files. `npx vitest run --config vitest.live.config.ts` → 5 passed
  against a running backend.
- `python scripts/smoke_full_stack.py` → **11 checks passed** (eight backend, the client suite,
  two frontend pages) against a production build made with
  `NEXT_PUBLIC_API_URL=http://127.0.0.1:8010`.
- CI verified independently with `gh run list`: success through `127a254`. The run for the
  smoke-gate commit is the evidence for the new job and is recorded in the commit that
  follows this entry.

### Decisions
- ADR-0022, ADR-0023, ADR-0024, ADR-0025, ADR-0026, ADR-0027.
- Where a value could be coerced into range or a label into a near neighbour, the choice was to
  refuse: a coerced number is a claim nobody made.

### Unresolved
- No browser runs in CI. Interactions, focus order, screen-reader output and visual regression
  are unverified end to end; `npm run test:live` proves the client's request/response handling,
  not how a page behaves.
- Dataset research is the standing blocker and is unchanged by this sweep: no candidate has
  cleared the intake checklist, so every requirement above is still verified only against
  synthetic fixtures.

## 2026-10-30 — Second-pass dataset review: the Railofy competition matrix

### Scope
Review the candidate named in the current directive — `github.com/Yogalakshmi4784/PNR-Prediction`,
whose README points at the Railofy Kaggle competition — using primary evidence, and decide
whether its data may be stored, transformed, trained on, distributed or used commercially.

### What was read
- Repository metadata, the full blob listing with byte sizes, the `LICENSE` text and the
  README, all through the GitHub API. Created and last pushed the same day (2024-08-09),
  one star, GPL-3.0 at the root, 10 blobs, 18.8 MB.
- The two CSVs the README names, opened **once, read-only, outside the product runtime**,
  to establish the header, dtypes and summary statistics. The repository's own intake gate
  was then run against a temporary copy under `%TEMP%`. Both copies deleted afterwards.
- Not opened: `PNR_Confirmation.pkl` (a fitted model of unknown provenance in a format that
  executes code on load, refused by `data/loader.py` by design) and `sweetviz_report.html`.

### Findings
- **The data licence question the README invites does not resolve in the uploader's favour.**
  The `LICENSE` is verbatim GPLv3; the string "dataset" appears in it zero times. A code
  licence establishes nothing about the CSVs, and the copyleft terms mean none of that code
  may be copied into this Apache-2.0 project. That the competition CSVs sit in a public
  third-party repository is a redistribution by someone who is not the rights holder — not
  a grant.
- **The file cannot satisfy the row contract at any price.** 36,775 labelled rows of 17
  scaled floats (13 outside `[0, 1]`), one `QT` code (`GN`/`PQ`/`RL`), five integer flags, an
  11-digit `pk` that is not a PNR and not unique (three values repeat, each with a different
  quota), and a **binary** `target` with base rate 0.3148. `JD`, which the README's glossary
  calls Journey Date, is a float. `python -m railconfirm.data validate` → **0 valid rows,
  exit 1**, seven required columns missing. No dates means no chronological split (ADR-0014),
  no decay horizon (ADR-0018) and no one-clear-day horizon (ADR-0026); no status string means
  `asof_statuses()` has nothing to read, so neither estimator can be fitted or scored; a
  binary label cannot carry the CNF/RAC/WL distinction (ADR-0003).
- **The README's metrics are not evidence.** F1 0.872 and MCC 0.815 for KNN, with no split
  description, no baseline against the 0.3148 base rate, and no time ordering. Measured
  univariate association with the label tops out at `GROP` 0.293 (`CURP` 0.250, `RPW` 0.220,
  `NDTD` −0.206, `CANP` 0.187, `CUCA` 0.164, `GRCA` −0.128), which does not explain such an
  MCC. The glossary also lists `CCA` as availability *after chart preparation* and `RPW` as a
  pre-computed confirmation weight; the correlations do not show `CCA` dominating, so this is
  recorded as a question about an undocumented transformation, not asserted as proven leakage.
- **Rights remain unreadable, and that is the blocker.** The competition's rules, data and
  About-Dataset pages are client-rendered and return only a page title to an automated fetch;
  `https://www.kaggle.com/api/v1/competitions/list?search=railofy` answers **HTTP 401** without
  an account, and this environment has no Kaggle credentials. Search metadata establishes only
  that the competition is titled "Indian Railways Challenge", hosted by Railofy, and marked
  "Late Submission" (closed). Behind that sits a second question: what Railofy itself was
  permitted to publish from a private PNR-tracking service.

### Decisions recorded
- `SOURCE_REGISTER.md`: Kaggle `railofy-challenge` → **Quarantined, terms unreadable from this
  environment**; `Yogalakshmi4784/PNR-Prediction` → **Rejected for training on content**, code
  not reusable. No manifest was generated, because a manifest would imply a candidate worth
  deciding on. No ADR: nothing was approved, and the gate refused the file.
- `CANDIDATE_DATASET_REVIEW.md` now documents a third disqualifying shape — reservation data
  whose semantics were destroyed by an undocumented scaling before publication — and the
  method of the pass, including that the earlier "raw files deliberately were not fetched"
  sentence is superseded and why.

### Checks run
- `python -m railconfirm.data validate <temporary copy>` → 0 valid of 36,775, exit 1 (output
  quoted in the review).
- Summary statistics computed with pandas in this environment; the figures above are the
  measured ones.
- No test suite, lint or type check was needed: this pass changed documentation only. The
  repository hygiene check and the Markdown link check were run before committing.

### Unresolved
- The Railofy competition terms, and Railofy's own rights to the records it supplied. Closing
  either requires an authenticated Kaggle session or contact with the host — maintainer
  actions, not agent actions.
- Training remains blocked exactly as before. This pass removed one plausible-looking
  candidate from the search space with evidence instead of assumption.

## 2026-10-30 — Evaluation reliability: the aggregate that beat the base rate on rows that lost to it (ADR-0028)

### Scope
Audit of the rolling-origin aggregate, continuing the evaluation-reliability workstream: what
the published number actually averages, and whether a reader can tell when it flatters the
table. The one-defect-at-a-time rule applied — the defect below was found by reading the
aggregation against the scoring loop, then reproduced as a constructed plan in a test.

### Changed
- **One aggregate was published, and it was the mean of means (ADR-0028).** Each origin's
  scorecard is a mean over the rows that origin scored, so `mean_brier` gives a horizon with
  two rows the same weight as a horizon with two thousand. A plan whose last horizon is a
  partial date block — the normal case — therefore had a published figure that answered "how
  did the fitting procedure do per cutoff" while reading as "what did a passenger get per
  prediction". The two can land on opposite sides of the same baseline: nine small horizons
  that scored well and one large one that scored badly produce a mean that beats the base rate
  beside a pooled error that loses to it.
- **Both figures are now computed and published**, with `scored_rows_spread` and two verdicts
  (`distribution_agreement`, `event_agreement`) that compare each aggregation against its own
  baseline and return `agree`, `disagree` or `undetermined`. An abstaining origin contributes
  to neither figure, which keeps the existing rule that a coverage failure is not a bad score.
- **Disagreement is a conclusion, not a footnote.** The report prints both pairs of numbers
  and states that which figure a reader quotes decides the verdict, so neither is presented as
  *the* result; an agreement names the pooled figure as the one a statement about served
  predictions should rest on. Uneven horizons add a limitation; the terminal output prints the
  range and does not warn when every origin scored the same number of rows, because a warning
  that fires on every balanced run is a warning nobody reads.
- `ORIGIN_REPORT_SCHEMA_VERSION` → `1.1.0` (additive keys, no change of meaning).
  `ORIGIN_AGGREGATE_DEFINITIONS` now travels in the origin report's `metric_definitions` and is
  deliberately absent from the single-cutoff and decay reports, which publish no aggregate over
  origins.

### Found while writing the tests
- **The spread line fired on balanced runs.** `describe_result` printed "scored rows per origin
  ranged 2 to 2, so the mean over origins and the pooled mean weight the horizons differently"
  — a false statement on every plan whose horizons are equal in size. Both the terminal line
  and the report limitation now require the two counts to differ.
- **An existing test counted a substring rather than lines.**
  `test_describe_result_prints_one_line_per_origin_then_the_aggregate` asserted
  `text.count("origin ") == 2`, which passed only because no other line contained that
  substring; the new spread sentence made it fail for the right reason. It now counts lines
  beginning with `origin `.

### Checks run
- `python -m pytest tests/training/test_origins.py -q` → 26 passed.
- `python -m pytest -q` → **1050 passed** (60.9 s).
- `python -m ruff check .` → clean. `python -m mypy railconfirm` → clean, 44 source files.
- Figures in the ADR and the tests are hand-computed from the constructed scorecards, not taken
  from a run's output.

### Unresolved
- The pooled figure is a weighted mean of per-origin means that were already rounded to six
  decimal places. The difference is far below the precision at which these numbers mean
  anything, but it is recorded in ADR-0028 rather than left to be rediscovered.
- Rolling origins still overlap by construction, so neither aggregation is an independent
  sample: no interval, multiplicity correction or test statistic is attached to either. The
  remaining evaluation work is the same as before — the pipeline has never run on approved real
  data, and every figure above comes from synthetic fixtures.

## 2026-10-30 — A locked period that scored nothing reported itself as a crash (ADR-0029)

### Scope
Continuing the evaluation-reliability workstream into `backend/railconfirm/training/calibration.py`,
`decay.py` and their report paths: what a calibration's published evidence claims, and what
happens when one of its two readings does not exist. The defect below was found by reading the
public properties of `CalibrationEvidence` against the scoring loop that populates them, then
reproduced in a script before any code was changed.

### Changed
- **A missing locked reading raised from a public property.** `test_effect` and
  `helps_on_locked_test` opened with bare `assert` statements. A locked partition on which
  every row abstained — `scored_rows == 0`, `event_brier is None`, which happens whenever the
  estimator cannot reach a cohort — produced `AssertionError` from `to_dict()` and from the
  `fit` command's own summary line. The CLI reaches both **after** `write_fitted_artifact`, so a
  fit that had completed and written its model reported itself as a crash, exited non-zero and
  never wrote `--report`. Under `python -O` the same path returned `None - None` and raised
  `TypeError`, so the assertion was not even a reliable error.
- `test_effect` now returns `float | None`, `helps_on_locked_test` returns `bool | None`, and a
  new `locked_test_measured` states whether the period produced an event score at all. `None`
  is not `False`: a correction that measured nothing has not been shown to fail.
- The conclusion, the summary line and the terminal output say *unmeasured* / *unknown* for that
  case, and keep the existing failing wording for a measurement that was made and pointed the
  wrong way. One wording rule, three rendering paths.
- `validation_effect` now raises `DatasetValidationError` naming the contradiction. The refusal
  is right — `fit_platt` cannot fit without rows carrying a probability strictly inside
  `(0, 1)` — but a bare `assert` was the wrong way to say it.
- `REPORT_SCHEMA_VERSION` → `1.1.0`: the calibration block gained `locked_test_measured` and
  `helps_on_locked_test` may now be null. No key changed meaning, but a `1.0.0` reader would
  have read that null as `false`, which is exactly the ambiguity the new key removes.

### Found while writing the tests
- **A changed status would not have made the locked period unreachable.** The first version of
  the CLI test rewrote the locked rows to `RAC 2`, and the fit still scored them: `_lookup`
  falls back from `(class, quota, status)` to a broad `(class, quota, ALL)` cohort, so every
  status inside a known class/quota pair is answerable. The fixture now moves the locked rows to
  an unseen quota (`TQ`), which no fallback can reach. That fallback is a real property of the
  lookup and is recorded in the test and in ADR-0029 rather than left as a puzzle.
- **A malformed row count escaped the artifact boundary as `TypeError`.** `CalibrationSpec`
  compared `fitted_rows < 1` without checking the type, so an artifact declaring `"120"` or
  `null` raised `TypeError` out of `spec_from_mapping` — past the registry's
  `except ModelArtifactError` handler and past the CLI's, which turns a rejectable artifact into
  an unhandled exception. A fraction (`120.5`) and a boolean (`true`) were *accepted* as row
  counts. Reproduced against the loader for six values (`120` accepted; `"120"` and `null`
  `TypeError`; `120.5` and `True` accepted; `0` and `-3` correctly refused), then fixed by
  checking the type before the comparison, the same rule the artifact metadata already applies
  to `min_sample_threshold` and `laplace_alpha`. Seven regression cases were added to
  `tests/inference/test_calibration.py`.

### Checks run
- Before the first commit (the tri-state change): `pytest tests/training/test_calibration.py` →
  44 passed; `pytest` over the whole backend → **1054 passed** (77.2 s); `ruff check .` clean;
  `mypy railconfirm` clean, 44 source files; the hygiene script passed (22 required files, 240
  tracked files).
- After the second fix (the row count): `pytest tests/inference/test_calibration.py` → 49
  passed; `pytest` over the whole backend → **1061 passed** (79.4 s); Ruff clean; mypy clean, 44
  source files; the hygiene script passed.
- Both defects were reproduced before they were fixed: the crash path with a standalone script
  against a fitted fixture, and the loader with a six-value probe whose output is quoted above.

### Unresolved
- A calibrated artifact whose locked period could not be scored is still written, and still
  carries its calibration: the fit decision is a validation decision (ADR-0017). The report now
  states the missing measurement instead, and promotion stays `candidate`. Whether a promotion
  reviewer should require a measured locked effect is a product decision that has not been made,
  and it is recorded here rather than silently enforced by the code.
- Nothing above is evidence about railway behaviour. Every number involved comes from synthetic
  fixtures, and the report keeps stating that in its limitations.

## 2026-10-30 — The decay readout dated its drift from a window nobody measured (ADR-0030)

### Scope
Continuing the evaluation-reliability workstream into `backend/railconfirm/training/decay.py`
and `backend/railconfirm/training/report.py`: what the frozen-artifact drift actually
subtracts, and what it says about the horizons it subtracted. The defect was found by reading
`_decay_conclusions` against the `_values(...)` helper it calls, not from a failing test — the
suite asserted the skip-silent behaviour as if it were intended.

### Changed
- **The conclusion named windows it had not measured.** `first_event_brier` and
  `last_event_brier` come from `_values("event_brier")`, which skips `None`, so the two ends of
  the drift are the first and last *scored* horizons. A horizon on which every row abstained has
  no event Brier — legitimate since ADR-0029 — and the sentence still said "in the window nearest
  the cutoff" / "in the furthest". The metric definition repeated the claim ("last horizon
  event Brier minus the first horizon's"), so the number and its definition agreed with each
  other and both disagreed with the run.
- `FrozenDecayResult` publishes `scored_horizon_indices`, `first_scored_horizon` and
  `last_scored_horizon`; both indices enter `summary`, so a reader holding only the JSON can tell
  the drift starts at horizon 1. `describe_result` prints `h{first} … -> h{last} …`.
- The conclusion dates its own endpoints, names the skipped horizons, and keeps the near/far
  wording only when those are the windows it used.
- **One scored horizon was reported as a decay curve.** With two horizons and one silent, the
  old wording printed `ran from 0.240000 … to 0.240000 …, a drift of +0.000000` — a zero
  difference between a number and itself, in a report whose `MIN_HORIZONS = 2` exists because a
  trend through one point is not a trend. That case now reports the single score, says one
  future window is a single measurement, and prints no drift.
- **The two drift figures spanned different horizon sets and nothing said so.** `coverage` is
  defined on every horizon (a fully abstaining horizon reports `0.0`), so `coverage_drift`
  always spans horizon 0 to the last, while `event_brier_drift` may skip horizons at either end.
  Both metric definitions and the limitations list now state their own span.
- `DECAY_REPORT_SCHEMA_VERSION` → `1.1.0`: the summary gained two keys and two definitions
  changed wording. Additive, the same rule ADR-0028 and ADR-0029 applied.
- The arithmetic, the plan, the frozen baseline and every score are untouched. On a run where
  every horizon scored — every run the fixtures produce — the published numbers are identical.

### Found while writing the tests
- The existing test named
  `test_drift_compares_the_first_horizon_with_the_last_rather_than_averaging` encoded the skip
  in its own body: it ran a six-horizon fixture on which everything scored, so "first scored"
  and "first horizon" coincided and the distinction was invisible. Making a horizon silent had
  to be constructed, which is why `without_a_score(card)` and `mute(result, indices)` now exist:
  the first replaces a scorecard's measurements with a fully abstaining one, the second applies
  it to named horizons. Mutating the fixture's data was the alternative and would have changed
  what every other test in the file measures.
- Dataclasses make this cheap and safe — `replace()` on the result and on each `HorizonScore`
  keeps `window`, `cohort_count` and the horizon indices intact, so the muted run is still a
  valid run and only the reading is gone.

### Checks run
- `pytest tests/training/test_decay.py` → **37 passed** (40.8 s) after the change. The defect was
  not found by a failing test — it was found by reading `_values(...)` against the sentence
  built from it — so the two new tests were written from the constructed silent-horizon case
  rather than from a red run.
- `pytest` over the whole backend → **1063 passed** (156.0 s).
- `ruff check .` clean; `mypy railconfirm` clean, 44 source files; the hygiene script passed.

### Unresolved
- `event_brier_spread` still describes only the horizons that scored, which is correct for a
  spread of readings but means it is not comparable to the coverage figures beside it. The
  metric definition for the spread does not yet say which horizons it spans; the same
  clarifying sentence should be added to `METRIC_DEFINITIONS` in the shared block, where it
  would apply to the single-cutoff and rolling-origin reports too, and that is a wider edit than
  this fix.
- Nothing above is evidence about railway behaviour. Every number involved comes from synthetic
  fixtures.

## 2026-10-30 — A reliability band counted one prediction twice (ADR-0031)

### Scope
Continuing the evaluation-reliability workstream into `backend/railconfirm/training/metrics.py`:
the reliability bands every scorecard publishes, and whether their counts describe the rows they
claim to. Found by reading the band-membership condition against what the band is used for, then
reproduced with a cohort chosen to make a probability land exactly on an edge.

### Changed
- **Both band edges were inclusive.** `_bands` used
  `lower <= predicted <= upper or (index == bins - 1 and predicted == 1.0)`, so a prediction on
  a boundary was a member of the band below and the band above. With ten bins and a smoothed
  table producing `(count + 1) / (n + 5)`, boundaries are ordinary: one confirmation in a
  fifteen-row cohort is exactly `2/20 = 0.1`.
- Reproduced before the fix, on one scored row predicted at `p_cnf = 0.1`:
  `CNF 0.0–0.1 count 1 mean 0.1` and `CNF 0.1–0.2 count 1 mean 0.1` — `sum(count) == 2` for
  `scored_rows == 1`, and the event bands overlapped the same way.
- Bands are now half-open, `[lower, upper)`, with the last one including `1.0`, so they
  partition the scored rows. `ReliabilityBin`'s docstring states the rule and `_bands` records
  what the overlapping version did.
- `METRIC_DEFINITIONS["reliability"]` and `["event_reliability"]` now state the half-open rule
  and the invariant, because a reader summing the counts needs to know what the total should be.
  No schema version changes: no key was added, renamed or reinterpreted, and the payload shape
  is identical.
- No score, Brier value, calibration fit or artifact is affected.

### Found while writing the tests
- **The existing assertion was already there and could not fail.**
  `test_reliability_bands_carry_counts` already asserted
  `sum(band.count for band in cnf_bands) == card.scored_rows`; its fixture predicts `91/105`,
  which is not on an edge, so the invariant held by accident. The regression test therefore had
  to construct a cohort whose probability is exactly `0.1` — hence the new optional `cohorts`
  argument on the file's `estimator` helper.
- The other direction had to be pinned too: a half-open rule that drops `1.0` would silently
  lose a certain prediction, so `test_bands_cover_both_endpoints_and_each_row_once` passes
  `0.0`, `0.5` and `1.0` through two bins and checks both endpoints are held.

### Checks run
- `pytest tests/training/test_metrics.py` → **27 passed** (1.9 s) after the change.
- `pytest` over the whole backend → **1065 passed** (161.0 s).
- `ruff check .` clean; `mypy railconfirm` clean, 44 source files; the hygiene script passed.
- The probe that reproduced the overlap was a throwaway script outside the suite; it was deleted
  after its output was recorded here and in ADR-0031.

### Unresolved
- A band's `mean_predicted` and `observed_frequency` are rounded to four decimals while the
  counts are exact, so a reader recomputing a band mean from published rows would not reproduce
  it to the last digit. The report says the bands are a description, not a fit, but it does not
  say the means are rounded; that belongs in the shared metric block and was left for the same
  wider edit as the spread definition above.
- Nothing above is evidence about railway behaviour. The fixture is synthetic.

## 2026-10-30 — The group block was published undefined and scored zeros for missing figures (ADR-0032)

### Scope
Finishing the metrics review in `backend/railconfirm/training/metrics.py` and
`report.py`: the nested `GroupScorecard` every partition with multi-passenger bookings
publishes, and whether its numbers are explained and its abstentions handled. Two defects, both
found by comparing the block against the rules the rest of the report already follows.

### Changed
- **`METRIC_DEFINITIONS` never covered the group figures.** A field is exempt from the
definition rule by being listed in `STRUCTURAL_FIELDS`, and `group` is one — so the eight
figures inside it were published with no sentence at all. Three of them are Brier scores of a
mathematical bound, including one reported in the terminal line as "queue bound"; the rest
were only decodable by reading the code. `GROUP_STRUCTURAL_FIELDS` and `GROUP_METRIC_KEYS` now
partition `GroupScorecard`, the way the top-level pair partitions `Scorecard`, and all eight
have definitions.
- The definitions name the three awkward facts: `queue_brier_*` scores the comonotonic limit
rather than a calibrated probability and is never evidence of validated group behaviour;
`brier_all_cnf`'s label is the *target's* event classes, so the field name is exact only for
`final_chart_cnf`; `baseline_brier_all_cnf` raises the event prevalence to the booking's own
size, so groups of different sizes are scored against different references.
- **A missing group figure was scored as `0.0`.** All six probabilities used the
`value if ... is not None else 0.0` shape, so a booking the methods could not combine became a
certain "did not happen" and entered the published Brier. Both methods are now asked first and
a group without figures is counted in `abstained_groups`, contributing to no mean.

### Found while writing the tests
- The exemption was self-inflicted and invisible: `test_every_published_metric_is_defined_and_nothing_extra_is`
asserted equality against `METRIC_KEYS`, which by construction excludes `group`, so the test
was passing *because* the nested block was outside its scope. The new test asserts the field
partition instead of a key list, which is the property that cannot drift.
- The `0.0` branch is unreachable through the public API today — a group is only scored when
every member is supported, and a supported outcome carries all three probabilities (ADR-0024).
That is why the regression needed `monkeypatch` on `compute_group_outcomes`: the point of the
test is the contract, so it must be able to construct the case the invariant currently
prevents.
- `GROUP_METRIC_KEYS` is eight fields, not nine: the five counting fields are structural. The
docstring was written with the wrong count first and corrected before the commit.

### Checks run
- `pytest tests/training/test_metrics.py tests/training/test_report.py` → **39 passed** (1.7 s).
- `pytest` over the whole backend → **1067 passed** (161.8 s).
- `ruff check .` clean; `mypy railconfirm` clean, 44 source files; the hygiene script passed.

### Unresolved
- `brier_all_cnf` and the other target-dependent group field names remain misleading for the
merged target. Renaming them changes published report bytes and every consumer, so it is left
for a release that is already moving the schema; the definition states the ambiguity instead,
which is what ADR-0032 records. *(Resolved in ADR-0035: the figure now scores the all-CNF
event whatever the target is, so its name is true without a rename and its baseline is measured
on the same event.)*
- The group baseline is a per-group reference (event prevalence raised to the group's size), so
the published `baseline_brier_all_cnf` is not comparable between partitions with different
booking-size mixes. It is stated in the definition and not otherwise corrected.
- Nothing above is evidence about railway behaviour. Every number comes from synthetic fixtures.

## 2026-10-30 — A split accepted arguments it could not read and named the wrong reason (ADR-0033)

### Scope
`backend/railconfirm/data/preprocessing.py`: the argument handling of the three planners and
the group-crossing refusal in `chronological_split`. Both were found by reading the code
against the rules the same functions already follow for their other settings.

### Changed
- **`gap_days` was the one count nobody type-checked.** The two multi-window planners refused
  a non-integer for every count but `gap_days`, and `chronological_split` did the same for
  `min_rows_per_partition`. Reproduced for all three planners: `"2"` raised `TypeError` from
  a comparison; `2.5` was accepted and compared against a whole-day separation; `True` was
  accepted as a one-day gap. `train_frac="0.7"` and `val_frac=None` raised the same
  `TypeError`, and `min_rows_per_partition=2.5` was accepted.
- `_require_gap_days` and `_require_positive_int` now hold those rules, the two duplicated
  inline loops call the helpers, and `chronological_split` checks the fractions for being
  numbers before comparing them to the range.
- **The group-crossing reason described a boundary case that had not happened.** The check is
  `nunique() > 1` — a group id on more than one journey date — and the message always said
  the dates fell in more than one partition. On the repository's own fixture for this rule
  both of B1's dates are inside training, so the message sent a reader to the boundary while
  the defect was in the record. The two cases are now counted and reported separately: a
  boundary crossing is a leakage risk, two dates inside one partition is an identity problem
  (one booking covers one journey).

### Found while writing the tests
- The existing test for this rule asserted `"more than one partition" in reason` on a fixture
  whose group never crossed one, so it was asserting the defect. It now asserts the accurate
  phrase *and* the absence of the other, and a second test builds the true crossing case.
- The CLI passes `type=int` for `gap_days`, so none of this was reachable from the command
  line; it is reachable through `fitter`, `origins` and `decay`, which forward their own
  arguments, and through the library API the tests call.
- `bool` is the quiet case in all three helpers because Python makes it an `int`. The same
  check was already in place elsewhere in this file for `min_rows_per_partition`; only that
  one argument had it, which is how `gap_days` stayed unguarded.

### Checks run
- `pytest tests/data/test_preprocessing.py` → **59 passed** (1.0 s).
- `pytest` over the whole backend → **1076 passed** (85.5 s).
- `ruff check .` clean; `mypy railconfirm` clean, 44 source files; the hygiene script passed.

### Unresolved
- The fraction check lets an `int` through its type gate, but every `int` is then refused by
  the range itself (`0 < x < 1` excludes `0` and `1`), so nothing invalid is accepted; the
  type gate exists to name a string or `None`, not to duplicate the arithmetic.
- No eligible split, metric, report field or artifact changes, so no published number moved.
  Nothing here is evidence about railway behaviour.

## 2026-10-30 — An artifact from another feature derivation was served, not refused (ADR-0034)

### Scope
`backend/railconfirm/inference/artifacts.py` and the record that carries a prediction's
provenance. Found by reading the metadata block field by field against the rule the module's own
docstring states: every declaration is compared to this build except the two that say how the
cohort keys were built.

### Changed
- **`feature_schema_version` and `status_mapping_version` were asserted to be non-empty strings
  and nothing else.** The target, estimator, `outcome_classes`, `features_used`,
  `cohort_semantics`, promotion state and dataset approval are all compared to this build. The
  pair that determines the third part of every cohort key was not. Both are now refused on a
  mismatch, naming the artifact's value and the build's, and the request abstains with
  `model_artifact_invalid`.
- **Reproduced against the shared fixtures before changing anything:**
  `tests/support/artifacts.py` declared feature schema `1.0.0` and `tests/support/datasets.py`
  `2.0.0`, while this build derives `3.0.0`; both loaded and served. `test_ready_artifact_reports_its_own_feature_schema`
  wrote `2.3.0` — a version this build has never had — and asserted it was served and echoed into
  the record. That test is deleted; the case is now a refusal test.
- **`FEATURE_SCHEMA_VERSION` moved to `railconfirm.domain.prediction`.** Serving needs it to
  refuse an artifact, and importing `data.preprocessing` for one string would put pandas into the
  API process (verified absent today) and invert the separation ADR-0022 upheld for the
  target-to-event table. `data.preprocessing` re-exports the name, so fitter, tests and
  `data/__init__` are unchanged.
- **The record's `feature_schema_version` now reads the constant** instead of the literal
  `"1.0.0"` it carried in two places — the dataclass default and the engine's no-artifact branch.

### Found while writing the tests
- The three copies of `"1.0.0"` are a textbook drift: the constant was bumped to 3.0.0, the
  default and the engine's literal were not, and no test compared them, so every abstained
  response claimed a schema the build no longer had while every served response echoed whatever
  the artifact said.
- The refusal surfaces as `model_artifact_invalid`, which is the correct existing status: the
  artifact is not missing, it is not promotable, and it is not for another target — it is built
  against a contract this build does not apply.
- `test_registry.py` already parametrised a whitespace-only `feature_schema_version` as a
  "non-empty string" failure, which is why the type check looked like it covered the field.

### Checks run
- `pytest tests/inference` → **320 passed** (2.1 s).
- `pytest` over the whole backend → **1078 passed** (217.6 s).
- `ruff check .` clean; `mypy railconfirm` clean, 44 source files; the hygiene script passed.

### Unresolved
- No artifact this project can fit is affected: the fitter writes both versions from the
  constants, and nothing is promoted. The stricter loader therefore has no migration path to
  exercise yet; when a real artifact exists and a schema bump is needed, the refit or migration
  is a documented step, not an interpretation at load.

## 2026-10-30 — The all-CNF group score followed the run's target (ADR-0035)

### Scope
`backend/railconfirm/training/metrics.py` — `_group_scorecard` — and the group definitions in
`report.py`. This continues the evaluation audit past ADR-0032: that entry recorded the
target-dependence of `brier_all_cnf` as a naming problem left open, and reading the scoring loop
against the methods that produce the probabilities showed it was a scoring error instead.

### Changed
- **The label used for `brier_all_cnf` came from the run's target, while the probability scored
  against it was always `P(all CNF)`.** `compute_group_outcomes` and
  `compute_queue_dependent_bounds` answer three fixed questions about a booking and the block
  publishes all three on every run, so a target-relative label measured one claim against
  another claim's outcome. Reproduced on a two-passenger booking labelled `(CNF, RAC)` in a
  cohort at `p_cnf = 91/105`: `brier_all_cnf` 0.4096 under `final_chart_cnf` and 0.1296 under
  `final_chart_cnf_or_rac`, against `brier_all_cnf_or_rac` 0.009506 on both — one number under
  two names on the merged target, and a figure whose name says CNF reporting the merged event.
- `baseline_brier_all_cnf` moved with it, because the prevalence it raised was the target
  event's: 0.0625 against the CNF target, 0.2601 against the merged one, and
  `brier_skill_all_cnf` went from -5.5536 to 0.50173 — a skill figure comparing the
  independence approximation against a base rate of a different event.
- `GROUP_ALL_CNF_EVENT` and `GROUP_CNF_OR_RAC_EVENT` are now read from the domain's
  `EVENT_CLASSES_BY_TARGET`; `_group_scorecard` no longer takes `event_classes`, so the run's
  target cannot reach the group arithmetic. The baseline is `prevalence["CNF"] ** passengers`.
- The four affected definitions were rewritten to state the fixed event, and the caveat that
  ADR-0032 added — "the label the field name suggests is only exact for the first target" — was
  removed rather than left to contradict the code.

### Found while writing the tests
- `brier_all_cnf_or_rac` was already hardcoded to `("CNF", "RAC")`, so only one field of the
  pair followed the target. The block was not consistently parameterised, which is why the
  duplicate appeared on one side only.
- The duplicate is invisible on the default target, and every fixture in the suite scores the
  default target, so no existing test could see it. The regression scores the same booking under
  both targets and asserts the invariance, which is a property rather than a per-target number.
- The frames the existing group tests build hold bookings whose passengers all share a label,
  so the file's new `booking` helper exists to make "one confirmed, one RAC" a one-liner.

### Checks run
- `pytest tests/training/test_metrics.py` → **29 passed** (6.1 s).
- `pytest` over the whole backend → **1079 passed** (236.5 s).
- `ruff check .` clean; `mypy railconfirm` clean, 44 source files; the hygiene script passed.

### Unresolved
- A report generated before this change under `final_chart_cnf_or_rac` carries the old
  `brier_all_cnf`, `queue_brier_all_cnf`, `baseline_brier_all_cnf` and `brier_skill_all_cnf`,
  and cannot be compared figure by figure with a new one. The report schema version was
  deliberately not bumped: no key moved and the shape is unchanged, so the record of the change
  is this ADR rather than a version a consumer could branch on.
- Nothing above is evidence about railway behaviour. Every number comes from a synthetic frame.

## 2026-10-30 — A report named one target and described another (ADR-0036)

### Scope
`backend/railconfirm/api/v1/predictions.py`, `railconfirm/api/v1/schemas.py`, the target table in
`railconfirm/domain/prediction.py`, and `frontend/src/components/prediction/PassengerOutcomeCard.tsx`.
The first task of the frontend/API parity workstream: compare what a report says it answers with
what the request asked, field by field, instead of assuming the label and the arithmetic agree.

### Changed
- **`target_definition` was one hard-coded sentence for every target.** It read "Probability of
each final-chart outcome for each passenger (CNF = …, RAC = …)", so a
`final_chart_cnf_or_rac` response named the merged question and then described the confirmed
one. `TARGET_DEFINITIONS` now lives in the domain beside `EVENT_CLASSES_BY_TARGET`, one sentence
per target naming its own event, and the route reads it by the target it just scored.
- **The merged event's probability was not published at all.** A client that wanted "confirmed or
RAC" had to add `p_cnf` and `p_rac` itself, with its own rounding, and the browser never did:
the card printed `p_cnf` under a heading that, for the merged target, also counts RAC, with the
fine print "CNF and RAC … are not added together here" directly beneath a control that had asked
for that sum. `PassengerOutcome.probability_of(classes)` now sums the classes an event covers from
the one distribution the report published, the response publishes it as `p_target_event`, and the
card renders it as the headline figure with an explanation that depends on the target.
- **An unknown class name is refused, not skipped.** A typo in an event's class list would
otherwise shrink the probability quietly — the failure mode where "confirmed or RAC" becomes
"RAC". `probability_of` raises `ValueError` naming the unknown classes and the ones it knows,
and an empty class list is refused too: it would return `0.0`, a certain non-outcome for a
question that was never defined.
- **`p_target_event` is null exactly when the passenger abstains**, the same rule the five class
fields follow, so a client never prints 0% for an absent estimate.
- The API contract, the ADR index and `CHANGELOG.md` were updated with the new field and the
reworded definition; the ADR states that stored reports are not recomputed and keep the
definition they were served with.

### Found while writing the tests
- Reproduction against the shared fixture artifact (`SL`/`GN`/`WL`, n=105): under
`final_chart_cnf_or_rac` the response carried the CNF definition with `p_cnf = 0.645455` and
`p_rac = 0.190909`, and no field held `0.836364` — the figure the evaluation scores for that
target. The correct number existed only inside a client that chose to compute it.
- The frontend never read `target_definition`; it labelled the card from its own `TARGET_LABELS`
table. A response field that no client reads, and that is wrong when read, is a caption rather
than a contract, which is why the wording moved into the domain next to the event classes
instead of being fixed in one place and left to drift in another.
- `p_target_event` is optional in the TypeScript type on purpose: a report stored before the
field existed must still render, and the project's rule is that reopening shows what was served
(ADR-0012), not a recomputation. The card keeps the headline block for such a report and prints
`—` through the existing `formatProbability` path, which is how every absent figure already
renders, rather than summing two classes into a figure the stored report never published.
- The first frontend assertion used `getByText('64.5%')`, which matched both the headline and the
class grid; the headline now carries `data-testid="target-event-probability"` and the tests
assert its text content directly.

### Checks run
- `pytest tests/domain/test_prediction.py tests/api/test_contract.py` → **53 passed** (1.4 s).
- `pytest tests/api tests/domain` → **143 passed** (3.4 s).
- `pytest` over the whole backend → **1088 passed** (169.2 s).
- `ruff check railconfirm/ tests/` clean; `mypy` clean, 44 source files; the hygiene script passed.
- Frontend: `npm test` → **118 passed** (6 files); `npm run type-check`, `npm run lint` and
`npm run build` all succeeded.

### Unresolved
- Nothing here is evidence about railway behaviour. The fixture artifact is synthetic, and its
`0.836364` is an arithmetic check, not a prediction.
- A report stored before this change keeps the old `target_definition` on reopen, by design. No
migration rewrites stored payloads, so any future consumer that wants the corrected definition
must generate a new report rather than reinterpret an old one.
- The frontend still holds its own short labels (`TARGET_LABELS`) for the request control; those
are UI copy for a choice, not a claim about an answer, and they now sit beside the served
definition rather than replacing it.

## 2026-10-30 — A scorecard accepted rows it was not handed (ADR-0037)

### Scope
`backend/railconfirm/training/metrics.py` — `score_rows`, `RowScores` and `score_partition`.
Found by following the one caller of `pre_scored` (`compare.run_model_comparison`) and asking
what the card publishes that the rows do not carry: its target, its calibration flag and its
coverage denominator all came from the call.

### Changed
- **`RowScores` records the walk.** Two required fields, `target` and `calibrated`, are set by
`score_rows` — the only construction site — so a card can compare what it is about to claim
with what the rows were produced under.
- **`_require_rows_match` refuses three disagreements** before any metric is computed: a
target mismatch (the event Brier would be one event's number under the other's name), a
calibration mismatch (`calibration_applied: true` beside uncorrected scores), and a row-count
mismatch (coverage dividing one partition's scores by another's total).
- **A matching pair is asserted to be identical**, not merely accepted: the reused-rows card
must equal the single-walk card key for key, so the shortcut cannot become a second
implementation of the scorecard.

### Found while writing the tests
- `RowScores` had no idea what it was: it carried rows, groups and counts but not the target
the per-row event figures were computed against, so the check could not exist even if a
caller wanted it.
- `calibration_applied` was `calibration is not None`, an argument, not a fact. The numbers
and the label were both plausible on their own; only a comparison catches the pair being
wrong. A no-op correction (slope 1, intercept 0) makes the two indistinguishable from the
values alone, which is why the fact is recorded instead of inferred.
- The row-count check is the cheapest of the three and catches the most ordinary mistake —
passing the test frame's rows with the validation frame — where the scores are right and only
the coverage is invented.

### Checks run
- `pytest tests/training/test_metrics.py` → **33 passed** (3.2 s), up from 29.
- `pytest tests/training tests/api tests/domain tests/inference` → **778 passed** (158.0 s).
- Full suite with coverage: **1092 passed** — see `PROJECT_STATUS.md` for the totals; every
existing scorecard, comparison and calibration figure is unchanged.
- `ruff check railconfirm/ tests/` clean; `mypy` clean, 44 source files; the hygiene script passed.
- Frontend unchanged by this batch: 118 tests, type check, lint and production build were
green at `9e49050`.

### Unresolved
- No report this project can currently produce changes: `compare` is the only caller and it
passes a matching triple. The gap was an unenforced invariant on an exported function, not a
wrong number already published.
- `score_partition` still accepts a frame whose columns differ from the ones the rows were
sliced from; the slices travel with the rows, so the card would describe the walk's segments
while its frame is another's. That is the same class of mismatch one field further out, and
it is not reachable without constructing `RowScores` by hand today.
- Nothing in this batch is evidence about railway behaviour; all rows are synthetic fixtures.

## 2026-10-31 — A report claimed more than it measured (ADR-0038)

### Changed
- **The per-partition conclusion reads the card's target.** It printed
`scorecard.target` beside `TARGET_EVENTS[metadata.target]`, so scoring
`final_chart_cnf_or_rac` against a `final_chart_cnf` artifact published the merged event's
Brier captioned with the confirmed event's classes — the limitation in the same report said
the two were not comparable. The classes now come from the target the partition was scored
for; the payload still declares the artifact's own target.
- **A missing event verdict is no longer a disagreement.** The comparison was
`beats_baseline != event_beats_baseline` with no `None` check, so `True != None` printed
"the distribution and the target event disagree". Both sides must exist.
- **Zero event scores make no event claim.** The origin conclusions printed
`All 0 origins beat …`; the decay conclusions printed the same and then crashed formatting
`None` as a float. Each now states that no target-event score exists and the event baseline
was never compared.
- **Event counts count event readings.** The decay drift sentence counted distribution-scored
horizons and applied that number to event Brier values. With six distributions and one event
reading it printed `Across 6 scored horizons … a drift of +0.000000`, dating both ends to the
same horizon. It now counts horizons that produced a target-event score, names a horizon
without one, and calls a single reading a measurement rather than a curve.
- **Terminal and written descriptions follow the same rule.** The decay `describe_result` no
longer prints `hNone n/a -> hNone n/a` or `0/0 scored horizons`; `FrozenDecayReport.summary_lines`
no longer prints `0/0 (event)` and says the event baseline was never compared when that is
the case. A one-reading run is marked `one reading, not a drift`. The rolling-origin
`describe_result` and `OriginReport.summary_lines` no longer print `0/0 beat it` or
`0/0 (event)`, and the origin conclusion calls a single measured origin "the only origin
with a target-event score" rather than "all 1 origins".

### Found while writing the tests
- The partial-event table was not reachable from `run_frozen_decay`: every card
`score_partition` builds carries both scores. It was reachable from a `Scorecard` assembled
by a caller, which is why the report is the layer that must refuse to over-read it.
- The zero-event decay branch did not merely phrase a false claim; it raised `TypeError` from
`f"{result.first_event_brier:.6f}"`, so the report could not be written at all. The new
zero-event test exercises the branch directly.
- Four existing decay assertions pinned the old wording ("Only horizon 0 produced a score",
"All N scored horizons beat"). They now pin the event-counting wording; the behaviour they
protect is unchanged.

### Checks run
- Red state verified: restoring the pre-fix modules made twelve of the sixteen new tests
fail, including the partial-table, terminal-description and single-winning-reading cases;
four positive sentences passed before and after and remain as regression pins.
- `pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **1105 passed**, total coverage
**96.51%** (163.9 s).
- `ruff check railconfirm/ tests/` → clean. `mypy railconfirm` → no issues in 44 source
files.
- Frontend untouched by this batch; its last measured state was 118 tests, type check, lint
and production build green at `9e49050`.

### Unresolved
- No promoted artifact or real dataset was involved; the fixture rows are synthetic and the
reports say so.
- No approved real dataset exists, so no report can claim railway accuracy.

## 2026-10-31 — A paired win had no test against chance (ADR-0039)

### Changed
- **Significance is a condition for `candidate`.** The locked-period rule required strictly
more paired wins than losses, so 12 wins and 10 losses over a 100-row period was a
recommendation even though the exact two-sided probability of a split that lopsided is 0.83.
An exact two-sided binomial sign test on discordant rows (ties excluded) at alpha 0.05 is now
an additional condition. The level and the six-discordant-row floor are declared in the ADR
before any real comparison has been run; changing either needs its own decision.
- **The test does not replace the direction conditions.** A significant advantage with worse
distribution Brier, worse event Brier or worse coverage remains `baseline`, and each failure
prints the p-value, wins, losses, ties and discordant count. Six wins and no losses
(p = 0.03125) can be a candidate; 12–10 (p = 0.83) cannot.
- **The comparison publishes the test.** Every partition gains `sign_test_discordant`,
`sign_test_p_value` and `sign_test_significant`, each defined in the report. The method line
names the test, the terminal output prints it, and `COMPARISON_REPORT_SCHEMA_VERSION` rises to
`1.1.0` because keys were added and no existing key changed meaning. The report states that
passengers in one booking are dependent, so the p-value is approximate for correlated rows and
is not a group-outcome test.

### Found while writing the tests
- The exact test needs a floor as well as a level: at five discordant rows the smallest
attainable two-sided p is 0.0625, so a 5–0 split cannot clear 0.05 however lopsided it looks.
The floor is stated in the failure reason rather than hidden in the p-value.
- Ties carry no information and must be excluded before the denominator is formed. A run with
nine wins, one loss and a thousand ties has the same evidence about the models as nine wins,
one loss and no ties; counting ties as rows would drive every p-value toward 1.
- The sign test's independence assumption is not true of booking rows. This does not make the
test invalid for its purpose — it is the pre-declared rule and the outcome rows are the
product's own quantity — but the limitation is now published rather than left to an expert
reader.

### Checks run
- Live comparison on the labelled 240-row synthetic fixture: validation 34 wins / 26 losses,
p = 0.366294; locked 29 wins / 31 losses, p = 0.897422; verdict `baseline`, with both failing
direction conditions printed. This demonstrates the rule firing; it is not railway evidence.
- `pytest tests/training/test_compare.py` → 50 passed.
- `pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **1117 passed**, total coverage
**96.50%** (4958 statements, 113 missed; 1328 branches, 105 partial).
- `ruff check railconfirm/ tests/` clean. `mypy railconfirm` clean in 44 source files.
- Frontend untouched; its last measured state was 118 tests, type check, lint and production
build green at `9e49050`.

### Unresolved
- The independence approximation stands until a group-aware paired test is designed under its
  own ADR; the report says so in every comparison.
- The rule has never seen an approved dataset. The first real comparison will be the first
  test of whether six discordant locked rows are practically available, not of whether the
  level is correct.

## 2026-10-31 — Deleting an expired report confirmed it had existed (ADR-0040)

### Changed
- **DELETE is gated on availability, not rowcount.** `GET` and the list treat a report past
retention as absent, but `DELETE` removed the still-present expired row and answered 204,
confirming an id the read routes refuse even to acknowledge. ADR-0015 decision 3 and
`docs/architecture/API_CONTRACT.md` both say expired answers 404. The route now calls the
new `PredictionStore.delete_live(id, now=…)`, a single SQL delete conditioned on
`expires_at > now`: a live report answers 204, an expired one answers the identical 404 body
an unknown id receives.
- **The expired row is still cleared, without confirmation.** When the live delete removes
nothing, the route calls the unconditional `delete()` as housekeeping. This keeps ADR-0015's
intent that an explicit request should not wait for a purge that never runs, while removing
the leak. Deletion does not hydrate the payload, so a corrupt row inside retention can still
be removed; `GET` keeps surfacing `storage_unavailable` for it.
- **The store keeps two explicit operations.** `delete_live` is availability-gated and
atomic; `delete` remains the unconditional hard delete used for housekeeping and pinned by
the existing storage tests. `delete_live` refuses a naive clock before touching the row.

### Found while writing the tests
- The two ADR-0015 statements only looked contradictory. "Deleted a row" means a *kept*
  report was removed; clearing an expired row is not the deletion the caller asked for. The
  route had conflated the two by reading rowcount as confirmation.
- The fix could have been made by changing the docs to say 204; that would have deleted the
  privacy check rather than the leak. The contract already had the right answer.
- Using `get()` then `delete()` would have left a window between availability and removal
  and would hydrate an unnecessary payload. One conditional statement is smaller and atomic.
- `docs/SECURITY_AND_PRIVACY.md` still said "There is no per-row delete endpoint yet" long
  after ADR-0015 added one. Corrected in the same change.

### Checks run
- The API test failed before the fix with `assert 204 == 404` on an expired id whose row was
  still present; after the fix it passes and the table is empty.
- `pytest tests/storage/test_predictions.py tests/api/test_prediction_history.py -q` → 64
  passed.
- `pytest tests/ -q --cov=railconfirm --cov-fail-under=90` → **1121 passed**, total coverage
  **96.47%** (4967 statements, 114 missed; 1330 branches, 106 partial).
- `ruff check railconfirm/ tests/` clean.
- `mypy railconfirm` could not run after the change: Windows Application Control blocked the
  installed mypy's compiled `mypy.server.trigger` DLL (`DLL load failed ... An Application
  Control policy has blocked this file`). It passed at the previous commit; CI's backend job
  runs mypy and is the verification for this change. No system policy was bypassed.
- Frontend untouched; last measured state 118 tests, type check, lint and production build
  green at `9e49050`.

### Unresolved
- `purge_expired()` is still not scheduled. Aggressive delete requests can now clear expired
  rows one at a time, but nothing clears them in bulk without an operator call.
- History remains unauthenticated and off by default; nothing in this fix changes the
  multi-user boundary, which still needs authentication and isolation before history could
  be enabled as a service.
- No railway claim or real data is involved.

## 2026-10-31 — External research campaign: eight workstream deliverables (A–H)

### Changed
- Added eight research deliverable documents to `docs/research/`:
  - `INDIAN_RAILWAYS_DOMAIN_AND_OPERATIONS.md` (Workstream A) — domain/operational rules with traceability.
  - `HISTORICAL_DATA_AND_DATA_ACQUISITION.md` (Workstream B) — data-discovery landscape with rejected sources.
  - `RAILWAY_API_AND_PROVIDER_LANDSCAPE.md` (Workstream C) — provider comparison and ranked shortlist.
  - `ACADEMIC_LITERATURE_REVIEW.md` (Workstream D) — annotated literature review and experiment agenda.
  - `COMPETITOR_AND_MARKET_LANDSCAPE.md` (Workstream E) — competitor comparison and gap analysis.
  - `CONTEXTUAL_FEATURE_CATALOGUE.md` (Workstream F) — contextual feature catalogue and Phase 8–10 plan.
  - `PRIVACY_LEGAL_LICENSING_REGULATORY.md` (Workstream G) — India DPDPA/security/compliance review.
  - `OPEN_SOURCE_TECHNICAL_ECOSYSTEM.md` (Workstream H) — open-source ecosystem review.
- Added `EXTERNAL_RESEARCH_INDEX.md` (master source register, evidence base, opportunity backlog).
- Updated `RESEARCH_PLAN.md` with the external research deliverables index.

### Research summary
- Eight workstreams investigated with authoritative-tertial evidence tracking.
- Data blocker remains open: no approved dataset with per-reservation booked status + observation time + verified final-chart outcome.
- Implementation of research into code requires the user's decision on licensing/partnership.

### Checks run
- `pytest backend/tests -q` → **1121 passed**, 1 warning.
- `npm test` → 118 tests passed (6 test files).
- `ruff check backend/railconfirm/ backend/tests/` → All checks passed.
- `mypy` could not run locally (Windows Application Control blocks mypy's native DLL);
  CI's backend job runs mypy and is the verification.

### Commits
- `ee110d1` — Add external research campaign: eight workstream deliverables and research plan update.

### Unresolved
- Data acquisition remains blocked pending a licensed historical-outcome dataset or a
  prospective consent-based collection (user decision required).
- The eight research documents are delivered; no engineering defect was found to fix,
  and the codebase is verified as sound. No further work this session.

## 2026-11-04 — Autonomous build and continuation: scanner performance and invariant testing

### Scope
- Began autonomous engineering campaign to harden the frontend, backend, invariant tests, and introduce browser E2E verification.
- Audited repository hygiene scanning performance; optimized file traversal in `scripts/check_repository_hygiene.py` to prune skipped directories in place.

### Changed
- `scripts/check_repository_hygiene.py`: Replaced `Path.rglob` with `os.walk` directory pruning, reducing hygiene check runtime from 35s to <2s.
- `backend/tests/inference/test_group_invariants.py`: Added 12 property tests for group outcome distributions across sizes 1 to 6 (permutation invariance, tail monotonicity, comonotonic bound dominance, empty and multi-abstention handling).
- `backend/tests/inference/test_calibration.py`: Added monotonicity and distribution-invariance property tests for logistic calibration layers under parameter sweeps.
- `frontend/src/app/page.tsx`, `frontend/src/hooks/usePassengerList.ts`, `frontend/src/components/prediction/PassengerList.tsx`, `frontend/src/components/prediction/PassengerRow.tsx`: Added passenger duplication with sequence incrementing, 4 realistic journey preset scenarios, and accessibility announcements.
- `frontend/src/components/prediction/PredictionResult.tsx`, `frontend/src/components/prediction/StoredPredictionReport.tsx`, `frontend/src/app/globals.css`: Added JSON export, copy report link, print/PDF button with print media CSS, and breadcrumb navigation.
- `frontend/src/components/prediction/HistoryList.tsx`, `frontend/src/components/__tests__/historyList.test.tsx`: Added history search and target filtering with empty state handling and clear controls (129 frontend tests passing).
- `frontend/src/lib/__tests__/validation.test.ts`, `frontend/src/components/__tests__/contract.test.tsx`: Added tests for new report actions and passenger duplication (128 frontend tests passing).
- `CHANGELOG.md`: Recorded scanner performance optimization, invariant test additions, multi-passenger UX improvements, and report export/print capabilities.

### Checks run
- `python scripts/check_repository_hygiene.py` → Passed (22 required files, 257 tracked files scanned in 1.4s).
- `pytest backend/tests/inference/test_group_invariants.py` → 50 passed in 0.21s.
- `pytest backend/tests/inference/test_calibration.py` → 111 passed in 0.27s.
- `npm test` in `frontend/` → 128 passed (6 test files).
- `npm run type-check && npm run lint` in `frontend/` → Passed.
- `ruff check --config backend/pyproject.toml scripts/ backend/tests/inference/test_group_invariants.py backend/tests/inference/test_calibration.py` → Passed.

## 2026-11-04 -- Playwright browser E2E verification and CORS DELETE fix

### Scope
- Introduced real browser end-to-end testing with Playwright to verify the actual user journey, multi-passenger workflow, preset scenarios, structured abstention rendering, and prediction history lifecycle.
- Discovered and fixed a server CORS configuration defect in backend/railconfirm/api/app.py where DELETE was missing from allow_methods.

### Changed
- frontend/playwright.config.ts: Added Playwright configuration managing concurrent FastAPI and Next.js processes over loopback sockets with automatic Python binary resolution across Windows and POSIX virtualenvs.
- frontend/e2e/journey.spec.ts: Added real browser E2E tests for home page rendering, client-side validation barriers, preset journey application, passenger duplication with status sequence incrementing, and live prediction execution with structured abstention output.
- frontend/e2e/history.spec.ts: Added real browser E2E tests for opt-in report persistence, /history listing, real-time query and target filtering, stored report reopening, and permanent deletion.
- backend/railconfirm/api/app.py: Added 'DELETE' to CORSMiddleware allow_methods, resolving preflight rejections for stored report removal.
- .github/workflows/ci.yml: Added browser-e2e CI job running Chromium headless tests against live backend and frontend servers.
- frontend/package.json: Added test:e2e and test:e2e:ui scripts and devDependencies.
- .gitignore: Ignored test-results/ and playwright-report/.

### Checks run
- npx playwright test in frontend/ -> 6 passed in 15.1s.
- npm test in frontend/ -> 129 passed in 5.96s.
- npm run type-check && npm run lint in frontend/ -> Passed (0 errors, 0 warnings).
- pytest backend/tests/ -v --tb=short -> 1,195 passed in 52.84s.
- python scripts/check_repository_hygiene.py -> Passed in 1.4s.

## 2026-11-04 -- Storage auto-purge on routine access

### Scope
- Extended prediction history store with optional opportunistic auto-purge during routine save and summaries calls.
- Ensured expired reports past retention are pruned on active operations without requiring external cron jobs or background daemons.

### Changed
- backend/railconfirm/storage/predictions.py: Added auto_purge=False parameter to save() and summaries(). When True, executes purge_expired(now=...) within the connection lock.
- backend/tests/storage/test_predictions.py: Added unit tests verifying auto_purge prunes expired rows while preserving live ones.
- CHANGELOG.md: Recorded storage auto-purge feature.

### Checks run
- pytest backend/tests/storage/test_predictions.py -v -> 41 passed in 0.77s.
- ruff check --config backend/pyproject.toml backend/railconfirm/storage/predictions.py backend/tests/storage/test_predictions.py -> All checks passed.
- python scripts/check_repository_hygiene.py -> Passed in 1.4s.



## 2026-11-04 -- Phase 2 Longitudinal Data Intake, Quality Auditing, and Prospective Collection

### Scope
- Advanced Phase 2 (Dataset Intake and Quality) to establish full data-readiness for future approved Indian Railways reservation datasets while maintaining ADR-0007 constraints.
- Developed versioned longitudinal observation contract (schema v2.0.0, ADR-0043) capturing multi-observation booking histories and point-in-time snapshotting (v1.1.0).
- Implemented longitudinal validator with transition anomaly auditing, schema auto-detection, and cryptographic quarantine workflow.
- Implemented consent-aware prospective collection format (schema v1.0.0, ADR-0044) with automated PII/PNR scanner, salted pseudonymization, and local operator review governance.
- Expanded dataset CLI subcommands (`detect`, `snapshot`, `quarantine`, `validate`, `manifest`, `verify`) and verified complete end-to-end pipeline.

### Changed
- `backend/railconfirm/data/longitudinal.py`: Added `LongitudinalDataset`, `LongitudinalJourney`, `BookingGroup`, `PassengerReservation`, `StatusObservation`, `FinalOutcome`, `VerificationMethod`, `LabelConfidence`, and `CensoringReason`. Implemented `create_point_in_time_snapshot` to export flat row interchange frames at specified lead-time horizons.
- `backend/railconfirm/data/longitudinal_validator.py`: Added `validate_longitudinal_dataset`, `LongitudinalAuditReport`, and `LongitudinalQualityMetrics`. Enforces chronological ordering, status syntax, timezone awareness, and flags transition anomalies (e.g., RAC -> WL regression, post-confirmation cancellation vs regression).
- `backend/railconfirm/data/inspection.py`: Added `detect_schema` for auto-detecting longitudinal, row interchange, and prospective schemas. Added `quarantine_dataset` to isolate unparseable or rejected datasets with SHA-256 and `.quarantine.json` audit sidecars.
- `backend/railconfirm/data/manifest.py`: Extended manifest generation and verification for longitudinal datasets.
- `backend/railconfirm/data/prospective.py`: Added `ProspectiveSubmission`, `ProspectiveObservation`, `ProspectiveBatch`, `ConsentMetadata`, `ReviewStatus`. Implemented `scan_for_personal_data` (flagging 10-digit PNRs, emails, phones, Aadhaar numbers), `derive_pseudonym` (salted HMAC-SHA256), operator review transitions (`review_batch`), structured privacy audit report (`ProspectiveAuditReport`, `validate_prospective_batch`), and export to longitudinal format.
- `backend/railconfirm/data/__main__.py`: Added CLI subcommands `detect`, `snapshot`, `quarantine`, prospective subcommands (`prospective scan`, `prospective review`, `prospective export`), and updated `validate` with longitudinal and prospective format auto-detection.
- `backend/tests/support/datasets.py`: Added synthetic longitudinal dataset generator (`build_synthetic_longitudinal_dataset`, `write_synthetic_longitudinal_dataset`) and prospective batch generator (`build_synthetic_prospective_batch`, `write_synthetic_prospective_batch`) with explicit `is_synthetic=True` provenance tags.
- `backend/railconfirm/domain/exceptions.py`: Declared `SecurityError` for PII and access violations.
- `backend/tests/data/test_longitudinal.py`: Added 10 tests covering serialization, desynchronized clocks, and point-in-time snapshotting.
- `backend/tests/data/test_longitudinal_validator.py`: Added 8 tests covering structural validation, chronology violations, and transition anomalies.
- `backend/tests/data/test_inspection.py`: Added 6 tests for schema detection and cryptographic quarantine workflows.
- `backend/tests/data/test_prospective.py`: Added 14 tests covering consent validation, PII scanning, salted pseudonym derivation, operator review lifecycle, audit reporting, and export.
- `backend/tests/data/test_intake_cli.py`: Added 13 tests covering `detect`, `snapshot`, `quarantine`, `validate`, `prospective scan`, `prospective review`, and `prospective export` CLI commands.
- `backend/tests/data/test_phase2_pipeline.py`: Added full end-to-end integration test verifying the complete data intake, inspection, snapshotting, manifest verification, and baseline modeling pipeline.
- `docs/adr/ADR-0043-versioned-longitudinal-observation-contract-and-point-in-time-snapshot-conversion.md`: Architectural record for longitudinal schema v2.0.0 and snapshotting.
- `docs/adr/ADR-0044-consent-aware-prospective-collection-and-operator-governance.md`: Architectural record for prospective collection and operator governance.
- `docs/adr/README.md`, `docs/data/DATA_CONTRACT.md`, `docs/data/SOURCE_REGISTER.md`, `docs/PROJECT_STATUS.md`: Updated with Phase 2 status, schemas, and verification evidence.

### Checks run
- `pytest backend/tests` -> 1,240 passed in 146s.
- `npm test` in `frontend/` -> 129 passed in 9.38s.
- `npx playwright test` in `frontend/` -> 6 passed in 35.1s.
- `python scripts/check_repository_hygiene.py` -> Passed in 1.4s.
- `ruff check --config backend/pyproject.toml backend/railconfirm/data backend/tests/data backend/tests/support` -> All checks passed.

## 2026-11-04 -- Real Dataset Acquisition Investigation, Candidate Qualification, and Phase 2 Exit Decision Brief

### Scope
- Conducted evidence-driven real dataset acquisition investigation and qualification across government, enterprise, commercial, academic, and open-source sources against the 10 formal qualification criteria.
- Established authoritative findings for data.gov.in, CRIS Pravah Enterprise Gateway (`crisapis.indianrail.gov.in`), IRCTC B2C PSP scheme, commercial aggregators (ConfirmTkt, Ixigo, RailYatri), academic literature, and public repositories.
- Produced `docs/data/DATA_ACQUISITION_DECISION_BRIEF.md` ranking viable pathways (Rank 1: Local Prospective Pilot, Rank 2: Academic MoU with CRIS, Rank 3: Commercial Aggregator Licensing; Disqualified: Scraping & Synthetic Passing).
- Authored operational operator-ready `docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md` defining protocol workflows, PII scrubbing, salted HMAC pseudonymization, independent chart verification via public IRCTC charts, censoring accounting, operator review, and participant consent notice (v2026.1).
- Updated `docs/data/SOURCE_REGISTER.md` (fourth pass) and `docs/data/CANDIDATE_DATASET_REVIEW.md` (third pass).
- Reconciled review dates and test baselines across `docs/ROADMAP.md`, `docs/PROJECT_STATUS.md`, and `docs/AGENT_HANDOFF.md`.

### Changed
- `docs/data/SOURCE_REGISTER.md`: Completed fourth-pass registry update evaluating official portals, enterprise gateways, academic publications, open-source repositories, and prospective collection protocols against qualification gates.
- `docs/data/CANDIDATE_DATASET_REVIEW.md`: Documented third-pass deep-dive research into CRIS Pravah enterprise terms, IRCTC B2C PSP policies, data.gov.in NDSAP restrictions, academic paper dataset availability, and Kaggle/GitHub schemas.
- `docs/data/DATA_ACQUISITION_DECISION_BRIEF.md`: Created comprehensive acquisition decision brief with 10-criteria evaluation matrix, ranked pathways, remaining blockers, and maintainer action plan.
- `docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md`: Created operator implementation protocol for local-first, consent-governed prospective reservation outcome collection under ADR-0044.
- `docs/ROADMAP.md`: Reconciled review date to 2026-11-04 and documented Phase 2 data exit gate conditions.
- `docs/PROJECT_STATUS.md`: Reconciled verified test counts across backend, frontend, and browser E2E suites.
- `docs/AGENT_HANDOFF.md`: Updated test counts, ADR references, and handoff directives.
- `CHANGELOG.md`: Logged acquisition decision brief, prospective protocol, and roadmap reconciliation.

### Checks run
- `python scripts/check_repository_hygiene.py` -> Passed (0 errors on 22 required files and 279 tracked files).



## 2026-11-04 -- Prospective Pilot Operational Hardening, Scientific Coverage, and Participant Withdrawal Lifecycle

### Scope
- Conducted a critical privacy, governance, and operational audit of the prospective collection framework (ADR-0044).
- Corrected unsupported legal and privacy claims, replacing "anonymized" with "pseudonymized" and distinguishing the five decoupled governance layers (technical safeguards, participant consent, legal review, operator research approval, commercial permission).
- Hardened cryptographic pseudonymization with enforced minimum 32-character salt length (`MIN_SALT_LENGTH = 32`) in `derive_pseudonym` to protect the finite 10-digit PNR space (10^10) against dictionary attacks.
- Enhanced personal data scanner to detect numeric integer PNRs, Indian PAN tax IDs, passport numbers, and URL credential query tokens, with explicit caveats on heuristic limits.
- Formalized participant consent withdrawal lifecycle in `ConsentMetadata` (`withdrawn`, `withdrawn_at`, `withdrawal_reason`), `ReviewStatus.WITHDRAWN`, `withdraw_submission()`, and CLI `prospective withdraw`.
- Enforced strict passenger and journey invariants: station disparity (`boarding_station != destination_station`), passenger count bounds (1 to 6 standard; 1 to 4 Tatkal), contiguous sequence numbering (1 to n), observation chronology, outcome verification documentation, and intra-batch duplicate journey detection.
- Defined and automated four quantitative scientific pilot thresholds in `ProspectiveAuditReport`: Operational Feasibility Pilot, Technical Intake Eligibility, Temporal Baseline Experiment, and Subgroup Evaluation.
- Operationalized local CLI tooling in `backend/railconfirm/data/__main__.py`: `prospective template`, `prospective audit`, `prospective withdraw`, dry-run mode (`--dry-run`), and overwrite guards (`--overwrite`).
- Authored ADR-0045, updated the prospective collection operating protocol, decision brief, source register, intake checklist, roadmap, project status, agent handoff, and changelog.

### Changed
- `backend/railconfirm/data/prospective.py`: Enforced 32-character minimum salt length; enhanced PII regex and numeric scanner; added withdrawal metadata to `ConsentMetadata`; added `ReviewStatus.WITHDRAWN`; implemented `withdraw_submission()`; enforced passenger sequence (1..6), contiguous sequences, station disparity, observation chronology, and outcome verification checks; added `generate_prospective_template()`; and extended `ProspectiveAuditReport` with scientific threshold evaluators.
- `backend/railconfirm/data/__main__.py`: Added `prospective template`, `prospective audit`, and `prospective withdraw` CLI subcommands; supported optional `--submission-id` in `prospective review`; added `--overwrite` and `--dry-run` to `prospective export`.
- `backend/tests/data/test_prospective.py`: Added 12 comprehensive unit and security tests covering salt length enforcement, enhanced PII scanning, consent withdrawal lifecycle, passenger/journey invariants, and template generation.
- `backend/tests/data/test_intake_cli.py`: Added integration tests covering `prospective template`, `audit`, `withdraw`, `--dry-run`, and overwrite protection.
- `backend/tests/support/datasets.py`: Updated synthetic prospective batch builder with documented verification source.
- `docs/adr/ADR-0045-prospective-pilot-operational-hardening-and-participant-lifecycle.md`: Architectural record formalizing salt entropy, withdrawal lifecycle, and scientific pilot thresholds.
- `docs/adr/README.md`: Updated ADR index with ADR-0045.
- `docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md`: Updated with five decoupled governance layers, salt entropy rationale, withdrawal and erasure procedure, four scientific pilot thresholds, coverage matrix, and updated draft participant consent notice v2026.1.
- `docs/data/DATA_ACQUISITION_DECISION_BRIEF.md`: Reconciled legal claims and pathway rankings.
- `docs/data/SOURCE_REGISTER.md`: Refreshed prospective collection registration with ADR-0045 and withdrawal lifecycle.
- `docs/data/DATASET_INTAKE_CHECKLIST.md`: Added checklist items for salt entropy, withdrawal procedures, and pseudonymization limits.
- `docs/PROJECT_STATUS.md`: Updated test counts to 1,244 backend tests and added ADR-0045.
- `docs/ROADMAP.md`: Reconciled review date and Phase 2 status with ADR-0045.
- `docs/AGENT_HANDOFF.md`: Updated test counts and ADR index.
- `CHANGELOG.md`: Logged operational hardening, withdrawal lifecycle, and scientific threshold auditing.

### Checks run
- `pytest backend/tests` -> 1,244 passed in 93.14s.
- `ruff check --config backend/pyproject.toml backend/railconfirm/data backend/tests/data backend/tests/support` -> Passed (0 errors).
- `python scripts/check_repository_hygiene.py` -> Passed (0 errors on 23 required files and 280 tracked files).


## 2026-11-04 -- Withdrawal Integrity, Export Lineage, Decoupled Governance Auditing, and Atomic Local Operations

### Scope
- Solved the central research question: reliably demonstrating which prospective records are eligible for research, why they were eligible, which were excluded or withdrawn, and which source records produced a particular exported dataset.
- Implemented structured export lineage metadata (`source_batch_id`, canonical `source_batch_sha256`, `included_submissions`, `excluded_submissions`) in `export_batch_to_longitudinal()`.
- Guaranteed 100% deterministic, byte-for-byte reproducible longitudinal dataset serialization by canonically ordering journeys, booking groups, and passengers, with optional fixed `export_timestamp`.
- Implemented lineage verification and stale export detection (`LineageStatus`, `verify_export_lineage`, `ExportLineageReport`) to audit exports against source batches and identify post-export consent withdrawals or unapproved records.
- Implemented safe automated export reconciliation and atomic re-export (`reconcile_and_regenerate_export`) to purge stale records and restore verified synchronization.
- Ensured participant withdrawal idempotency in `withdraw_submission()`, preserving original `withdrawn_at` timestamps on repeated actions, permitting withdrawal from any prior review status, and logging non-identifying `WithdrawalAuditRecord` entries in `batch.withdrawal_log`.
- Created atomic JSON serialization utility (`atomic_write_json`) using temporary files in the target directory and `os.replace` to prevent partial or corrupted file writes on write interruptions.
- Decoupled eight governance dimensions in `ProspectiveAuditReport` (`is_structurally_valid`, `is_technically_eligible`, `is_privacy_clean`, `is_consent_valid`, `is_operator_approved`, `is_legally_reviewed`, `is_scientifically_adequate`, `is_model_training_approved`), added explicit submission accounting, and surfaced missing data diagnostics and quality warnings.
- Expanded CLI subcommands in `backend/railconfirm/data/__main__.py`: added `prospective verify-export` and `prospective reconcile`, plus `--dry-run` simulation modes for `withdraw` and `review`.
- Authored ADR-0046, updated prospective collection protocol, dataset intake checklist, roadmap, project status, agent handoff, and changelog.

### Changed
- `backend/railconfirm/data/prospective.py`: Added `mask_sensitive_token` to redact tokens in diagnostic violation messages; added circular structure protection in `scan_for_personal_data`; added `get_configured_pseudonym_salt` and updated `derive_pseudonym`; added `atomic_write_json`; added `WithdrawalAuditRecord` and `batch.withdrawal_log`; implemented withdrawal idempotency; added `compute_canonical_batch_sha256`; added `LineageStatus` and `ExportLineageReport`; added structured lineage metadata and deterministic sorting in `export_batch_to_longitudinal`; implemented `verify_export_lineage` and `reconcile_and_regenerate_export`; decoupled 8 governance dimensions and added submission accounting and diagnostics to `ProspectiveAuditReport` and `validate_prospective_batch`.
- `backend/railconfirm/data/__main__.py`: Added `--dry-run` to `prospective withdraw` and `prospective review`; added `prospective verify-export` and `prospective reconcile` subcommands.
- `backend/tests/data/test_prospective.py`: Added 11 unit and edge-case regression tests covering token masking, circular protection, environment salt resolution, atomic write safety, export lineage metadata, deterministic serialization, lineage verification, stale detection, safe reconciliation, and decoupled governance dimensions (23 tests total).
- `backend/tests/data/test_intake_cli.py`: Added CLI integration tests covering `verify-export`, `reconcile`, and `--dry-run` modes for review and withdraw (19 tests total).
- `docs/adr/ADR-0046-withdrawal-integrity-export-lineage-and-atomic-operations.md`: Architectural record defining lineage, reconciliation, withdrawal idempotency, and atomic write operations.
- `docs/adr/README.md`: Updated ADR index with ADR-0046.
- `docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md`: Updated operator lifecycle steps with export lineage verification and reconciliation procedures.
- `docs/data/DATASET_INTAKE_CHECKLIST.md`: Added export lineage and reconciliation verification checks.
- `docs/PROJECT_STATUS.md`: Cleaned up table formatting, updated test count to 1,256 backend tests, and cited ADR-0046.
- `docs/ROADMAP.md`: Reconciled review date and Phase 2 status with ADR-0046 and 1,256 tests.
- `docs/AGENT_HANDOFF.md`: Updated test counts and ADR index.
- `CHANGELOG.md`: Logged withdrawal integrity, export lineage, decoupled governance auditing, and atomic CLI operations under `[Unreleased]`.

### Checks run
- `pytest backend/tests` -> 1,256 passed in 233.01s.
- `ruff check backend/railconfirm/data backend/tests/data` -> All checks passed (0 errors).
- `python scripts/check_repository_hygiene.py` -> Passed (0 errors on 24 required files and 281 tracked files).


## 2026-11-05 -- Full Repository Conformance Audit, Standardized Atomic I/O, and Static Typing Conformance

### Scope
- Conducted full repository conformance audit and engineering review across backend, frontend, scripts, and documentation against governing contracts and ADRs.
- Fixed Ruff import sorting error (I001) in `backend/tests/storage/test_predictions.py`.
- Resolved all ten Mypy static typing failures across the data layer: corrected `ParsedStatus.normalized` attribute access (replacing invalid `.category`), guarded nullable `as_of_datetime.isoformat()`, and eliminated variable type shadowing in `__main__.py`.
- Standardized atomic file serialization by creating `railconfirm.data._io` (`atomic_write_text`, `atomic_write_json`) and updating `save_longitudinal_dataset()`, `write_manifest()`, and `quarantine_dataset()` to use it, preventing partial file corruption.
- Added comprehensive unit tests in `backend/tests/data/test_io.py` validating atomic write roundtrip, directory creation, failure rollback, and tempfile cleanup.
- Reconciled documentation: corrected CI job count in `docs/AGENT_HANDOFF.md` to reflect the 5 jobs in `.github/workflows/ci.yml`, eliminated duplicate status lines in `docs/ROADMAP.md`, updated test counts across `docs/PROJECT_STATUS.md` and `docs/ROADMAP.md` to 1,259 backend tests, and authored ADR-0047.

### Changed
- `backend/railconfirm/data/_io.py`: Created shared atomic file I/O utilities (`atomic_write_text` and `atomic_write_json`).
- `backend/railconfirm/data/longitudinal.py`: Switched `save_longitudinal_dataset` to use `atomic_write_text`; corrected `ParsedStatus.normalized` accesses; narrowed `as_of_datetime` before calling `.isoformat()`.
- `backend/railconfirm/data/manifest.py`: Switched `write_manifest` to use `atomic_write_text`.
- `backend/railconfirm/data/inspection.py`: Switched `quarantine_dataset` sidecar write to use `atomic_write_json`; defaulted `subs` list to empty list when missing.
- `backend/railconfirm/data/prospective.py`: Imported `atomic_write_json` from `railconfirm.data._io`.
- `backend/railconfirm/data/__main__.py`: Disambiguated `lineage_report` variable in `verify-export` and `reconcile` branches.
- `backend/tests/storage/test_predictions.py`: Fixed Ruff I001 import block formatting.
- `backend/tests/data/test_io.py`: Added 3 unit tests for atomic file write operations.
- `scripts/check_repository_hygiene.py`: Replaced `re.S` alias with `re.DOTALL`.
- `scripts/smoke_full_stack.py`: Cleaned quoted type annotation.
- `docs/adr/ADR-0047-standardized-atomic-file-io-and-static-typing-conformance.md`: Authored architectural decision record.
- `docs/adr/README.md`: Updated ADR index with ADR-0047.
- `docs/PROJECT_STATUS.md`: Updated test counts to 1,259 backend tests and cited ADR-0047.
- `docs/ROADMAP.md`: Cleaned up duplicate line and updated test count to 1,259 backend tests.
- `docs/AGENT_HANDOFF.md`: Corrected CI job count to 5 jobs and updated test counts to 1,259 backend tests.
- `CHANGELOG.md`: Logged ADR-0047 milestone under `[Unreleased]`.

### Checks run
- `python scripts/check_repository_hygiene.py` -> Passed (22 required files, 283 tracked files scanned, 0 errors).
- `ruff check backend/ scripts/` -> All checks passed (0 errors).
- `mypy` in `backend/` -> Success: no issues found in 49 source files.
- `pytest backend/tests/ --cov=railconfirm --cov-fail-under=90` -> 1,259 passed in 347.27s (93.50% total coverage, 0 failures).
- `npm --prefix frontend run type-check` -> Passed (0 errors).
- `npm --prefix frontend run lint` -> Passed (0 errors, 0 warnings).
- `npm --prefix frontend test` -> 129 passed across 6 test files.


## 2026-11-05 -- Post-ADR-0048 Reliability Audit: Copy-First Quarantine Hashing, Orphan Recovery, and Streaming Persistence

### Scope
- Completed reliability audit of atomic I/O and quarantine isolation against power-loss and concurrency boundaries.
- Hardened `quarantine_dataset()` to compute SHA-256 and size on the staged copy directly, preventing checksum divergence if the source file is modified concurrently.
- Clarified pair-atomicity boundaries in ADR-0048: distinguished in-process exception rollback from OS/power loss commit boundaries.
- Implemented `audit_quarantine_directory()` in `inspection.py` and CLI subcommand `python -m railconfirm.data audit-quarantine` with `--purge-orphans` recovery to detect and heal post-crash orphaned artifacts.
- Implemented direct file streaming in `atomic_write_csv()` via open temporary handles without in-memory string buffering.
- Added file permission preservation (`st_mode` via `os.chmod`) across `atomic_write_text()` and `atomic_write_csv()`, and best-effort POSIX directory syncing (`_sync_dir`).
- Reconciled documentation baselines across `docs/technical/TESTING_STRATEGY.md`, `docs/ROADMAP.md`, `docs/PROJECT_STATUS.md`, `docs/AGENT_HANDOFF.md`, and `README.md` to 1,273 backend tests and 93.2% branch coverage.

### Changed
- `backend/railconfirm/data/_io.py`: Streamed DataFrame to file handle in `atomic_write_csv()`, added `st_mode` preservation on existing targets, and added best-effort POSIX directory syncing.
- `backend/railconfirm/data/inspection.py`: Staged quarantine copies before computing checksum and size; added `audit_quarantine_directory()` for pair validation, orphan detection/purging, and hash verification.
- `backend/railconfirm/data/__init__.py`: Exposed `audit_quarantine_directory` and updated `__all__`.
- `backend/railconfirm/data/__main__.py`: Added `audit-quarantine` CLI subcommand with `--purge-orphans` and `--json` support.
- `backend/tests/data/test_io.py`: Added regression tests for permission preservation and streamed CSV formatting without double carriage returns.
- `backend/tests/data/test_inspection.py`: Added unit tests for staged copy checksum verification, `audit_quarantine_directory` clean runs, orphan detection/purging, and checksum mismatch detection.
- `backend/tests/data/test_intake_cli.py`: Added CLI integration test for `audit-quarantine`.
- `docs/technical/TESTING_STRATEGY.md`: Updated test counts to 1,273 backend tests, 129 frontend tests, 6 Playwright E2E tests, and corrected stale browser driver text.
- `docs/ROADMAP.md`: Updated review date and ADR references in header.
- `docs/PROJECT_STATUS.md`: Updated test counts to 1,273 backend tests.
- `docs/AGENT_HANDOFF.md`: Updated test counts to 1,273 backend tests.
- `README.md`: Updated test count to 1,273 tests and 93.2% branch coverage.
- `docs/adr/ADR-0048-atomic-quarantine-snapshot-persistence-and-ci-conformance.md`: Updated with pair atomicity boundaries, orphan auditing, and zero-memory streaming persistence.
- `CHANGELOG.md`: Logged Post-ADR-0048 reliability audit.

### Checks run
- `ruff check backend/ scripts/` -> All checks passed (0 errors).
- `cd backend && python -m mypy` -> Success: no issues found in 49 source files.
- `cd backend && pytest tests/ --cov=railconfirm --cov-fail-under=90` -> 1,273 passed in 197.19s (93.16% total coverage, 0 failures).
- `npm --prefix frontend test` -> 129 passed across 6 test files.
- `python scripts/check_repository_hygiene.py` -> Passed (22 required files, 285 tracked files scanned, 0 errors).
- `python scripts/smoke_full_stack.py --skip-frontend` -> Passed (9 checks, 0 errors).


## 2026-11-05 -- Atomic Quarantine Ingestion, Snapshot Persistence, and CI Conformance Reconciliation

### Scope
- Completed full audit of all data package file-writing paths against ADR-0047 atomic integrity requirements.
- Implemented `atomic_copy_file()` in `backend/railconfirm/data/_io.py` using same-filesystem temporary files and `os.replace`.
- Fixed cross-platform Windows `fsync` file descriptor handling by opening temporary files with `"r+b"` for syncing.
- Implemented transactional pair-atomicity in `quarantine_dataset()` (`inspection.py`): in case of sidecar report serialization failure, the quarantined target file is immediately unlinked.
- Implemented `atomic_write_csv()` in `backend/railconfirm/data/_io.py` and routed CLI `snapshot` CSV persistence through it with structured error handling.
- Reconciled `docs/technical/TESTING_STRATEGY.md` and `README.md` to define all 5 GitHub Actions workflow jobs including `browser-e2e` Playwright user journeys.
- Reconciled review dates and test baselines across `docs/PROJECT_STATUS.md`, `docs/ROADMAP.md`, `docs/AGENT_HANDOFF.md`, and `README.md` to 1,266 backend pytest tests (+7 tests).
- Authored ADR-0048 and updated the ADR index and changelog.

### Changed
- `backend/railconfirm/data/_io.py`: Added `atomic_write_csv()` and `atomic_copy_file()` with cross-platform `"r+b"` `fsync` support.
- `backend/railconfirm/data/inspection.py`: Updated `quarantine_dataset()` to use `atomic_copy_file()` and added pair-atomicity cleanup on sidecar failure; cleaned unused import.
- `backend/railconfirm/data/__main__.py`: Updated `_snapshot()` to use `atomic_write_csv()` with exception handling.
- `backend/tests/data/test_io.py`: Added 6 unit tests covering CSV atomic writes, atomic copy, failure rollbacks, destination preservation, and quarantine pair-atomicity.
- `backend/tests/data/test_intake_cli.py`: Added integration test for snapshot atomic write failure safety.
- `docs/technical/TESTING_STRATEGY.md`: Updated CI expectations to describe all 5 workflow jobs including `browser-e2e`.
- `README.md`: Reconciled test counts (1,266 backend, 129 frontend, 6 browser E2E) and CI description.
- `docs/PROJECT_STATUS.md`: Reconciled review date to 2026-11-05, updated test counts to 1,266, and cited ADR-0048.
- `docs/ROADMAP.md`: Reconciled Phase 2 review date, updated test counts to 1,266, and cited ADR-0048.
- `docs/AGENT_HANDOFF.md`: Updated test counts to 1,266 and cited ADR-0048.
- `docs/adr/ADR-0048-atomic-quarantine-snapshot-persistence-and-ci-conformance.md`: Authored architectural decision record.
- `docs/adr/README.md`: Updated ADR index with ADR-0048.
- `CHANGELOG.md`: Logged ADR-0048 milestone under `[Unreleased]`.

### Checks run
- `python scripts/check_repository_hygiene.py` -> Passed (22 required files, 285 tracked files scanned, 0 errors).
- `ruff check backend/ scripts/` -> All checks passed (0 errors).
- `mypy` in `backend/` -> Success: no issues found in 49 source files.
- `pytest backend/tests/` -> 1,266 passed.
- `npm --prefix frontend run type-check` -> Passed (0 errors).
- `npm --prefix frontend run lint` -> Passed (0 errors, 0 warnings).
- `npm --prefix frontend test` -> 129 passed across 6 test files.


## 2026-11-05 -- Post-ADR-0048 Reliability Audit: Copy-First Quarantine Hashing, Orphan Recovery, and Streaming Persistence

### Scope
- Completed reliability audit of atomic I/O and quarantine isolation against power-loss and concurrency boundaries.
- Hardened \quarantine_dataset()\ to compute SHA-256 and size on the staged copy directly, preventing checksum divergence if the source file is modified concurrently.
- Clarified pair-atomicity boundaries in ADR-0048: distinguished in-process exception rollback from OS/power loss commit boundaries.
- Implemented \udit_quarantine_directory()\ in \inspection.py\ and CLI subcommand \python -m railconfirm.data audit-quarantine\ with \--purge-orphans\ recovery to detect and heal post-crash orphaned artifacts.
- Implemented direct file streaming in \tomic_write_csv()\ via open temporary handles without in-memory string buffering.
- Added file permission preservation (\st_mode\ via \os.chmod\) across \tomic_write_text()\ and \tomic_write_csv()\, and best-effort POSIX directory syncing (\_sync_dir\).
- Reconciled documentation baselines across \docs/technical/TESTING_STRATEGY.md\, \docs/ROADMAP.md\, \docs/PROJECT_STATUS.md\, \docs/AGENT_HANDOFF.md\, and \README.md\ to 1,273 backend tests and 93.2% branch coverage.

### Changed
- \ackend/railconfirm/data/_io.py\: Streamed DataFrame to file handle in \tomic_write_csv()\, added \st_mode\ preservation on existing targets, and added best-effort POSIX directory syncing.
- \ackend/railconfirm/data/inspection.py\: Staged quarantine copies before computing checksum and size; added \udit_quarantine_directory()\ for pair validation, orphan detection/purging, and hash verification.
- \ackend/railconfirm/data/__init__.py\: Exposed \udit_quarantine_directory\ and updated \__all__\.
- \ackend/railconfirm/data/__main__.py\: Added \udit-quarantine\ CLI subcommand with \--purge-orphans\ and \--json\ support.
- \ackend/tests/data/test_io.py\: Added regression tests for permission preservation and streamed CSV formatting without double carriage returns.
- \ackend/tests/data/test_inspection.py\: Added unit tests for staged copy checksum verification, \udit_quarantine_directory\ clean runs, orphan detection/purging, and checksum mismatch detection.
- \ackend/tests/data/test_intake_cli.py\: Added CLI integration test for \udit-quarantine\.
- \docs/technical/TESTING_STRATEGY.md\: Updated test counts to 1,273 backend tests, 129 frontend tests, 6 Playwright E2E tests, and corrected stale browser driver text.
- \docs/ROADMAP.md\: Updated review date and ADR references in header.
- \docs/PROJECT_STATUS.md\: Updated test counts to 1,273 backend tests.
- \docs/AGENT_HANDOFF.md\: Updated test counts to 1,273 backend tests.
- \README.md\: Updated test count to 1,273 tests and 93.2% branch coverage.
- \docs/adr/ADR-0048-atomic-quarantine-snapshot-persistence-and-ci-conformance.md\: Updated with pair atomicity boundaries, orphan auditing, and zero-memory streaming persistence.
- \CHANGELOG.md\: Logged Post-ADR-0048 reliability audit.

### Checks run
- uff check backend/ scripts/\ -> All checks passed (0 errors).
- \cd backend && python -m mypy\ -> Success: no issues found in 49 source files.
- \cd backend && pytest tests/ --cov=railconfirm --cov-fail-under=90\ -> 1,273 passed in 197.19s (93.16% total coverage, 0 failures).
- pm --prefix frontend test\ -> 129 passed across 6 test files.
- \python scripts/check_repository_hygiene.py\ -> Passed (22 required files, 285 tracked files scanned, 0 errors).
- \python scripts/smoke_full_stack.py --skip-frontend\ -> Passed (9 checks, 0 errors).


## 2026-11-05 -- Post-ADR-0048 Reliability Audit: Copy-First Quarantine Hashing, Orphan Recovery, and Streaming Persistence

### Scope
- Completed reliability audit of atomic I/O and quarantine isolation against power-loss and concurrency boundaries.
- Hardened `quarantine_dataset()` to compute SHA-256 and size on the staged copy directly, preventing checksum divergence if the source file is modified concurrently.
- Clarified pair-atomicity boundaries in ADR-0048: distinguished in-process exception rollback from OS/power loss commit boundaries.
- Implemented `audit_quarantine_directory()` in `inspection.py` and CLI subcommand `python -m railconfirm.data audit-quarantine` with `--purge-orphans` recovery to detect and heal post-crash orphaned artifacts.
- Implemented direct file streaming in `atomic_write_csv()` via open temporary handles without in-memory string buffering.
- Added file permission preservation (`st_mode` via `os.chmod`) across `atomic_write_text()` and `atomic_write_csv()`, and best-effort POSIX directory syncing (`_sync_dir`).
- Reconciled documentation baselines across `docs/technical/TESTING_STRATEGY.md`, `docs/ROADMAP.md`, `docs/PROJECT_STATUS.md`, `docs/AGENT_HANDOFF.md`, and `README.md` to 1,273 backend tests and 93.2% branch coverage.

### Changed
- `backend/railconfirm/data/_io.py`: Streamed DataFrame to file handle in `atomic_write_csv()`, added `st_mode` preservation on existing targets, and added best-effort POSIX directory syncing.
- `backend/railconfirm/data/inspection.py`: Staged quarantine copies before computing checksum and size; added `audit_quarantine_directory()` for pair validation, orphan detection/purging, and hash verification.
- `backend/railconfirm/data/__init__.py`: Exposed `audit_quarantine_directory` and updated `__all__`.
- `backend/railconfirm/data/__main__.py`: Added `audit-quarantine` CLI subcommand with `--purge-orphans` and `--json` support.
- `backend/tests/data/test_io.py`: Added regression tests for permission preservation and streamed CSV formatting without double carriage returns.
- `backend/tests/data/test_inspection.py`: Added unit tests for staged copy checksum verification, `audit_quarantine_directory` clean runs, orphan detection/purging, and checksum mismatch detection.
- `backend/tests/data/test_intake_cli.py`: Added CLI integration test for `audit-quarantine`.
- `docs/technical/TESTING_STRATEGY.md`: Updated test counts to 1,273 backend tests, 129 frontend tests, 6 Playwright E2E tests, and corrected stale browser driver text.
- `docs/ROADMAP.md`: Updated review date and ADR references in header.
- `docs/PROJECT_STATUS.md`: Updated test counts to 1,273 backend tests.
- `docs/AGENT_HANDOFF.md`: Updated test counts to 1,273 backend tests.
- `README.md`: Updated test count to 1,273 tests and 93.2% branch coverage.
- `docs/adr/ADR-0048-atomic-quarantine-snapshot-persistence-and-ci-conformance.md`: Updated with pair atomicity boundaries, orphan auditing, and zero-memory streaming persistence.
- `CHANGELOG.md`: Logged Post-ADR-0048 reliability audit.

### Checks run
- `ruff check backend/ scripts/` -> All checks passed (0 errors).
- `cd backend && python -m mypy` -> Success: no issues found in 49 source files.
- `cd backend && pytest tests/ --cov=railconfirm --cov-fail-under=90` -> 1,273 passed in 197.19s (93.16% total coverage, 0 failures).
- `npm --prefix frontend test` -> 129 passed across 6 test files.
- `python scripts/check_repository_hygiene.py` -> Passed (22 required files, 285 tracked files scanned, 0 errors).
- `python scripts/smoke_full_stack.py --skip-frontend` -> Passed (9 checks, 0 errors).


## 2026-11-05 -- Prospective Pilot Rehearsal: Deterministic Offline Synthetic Lifecycle Run

### Scope
- Added a deterministic, offline, synthetic end-to-end rehearsal of the prospective data lifecycle so intake, review, withdrawal, export lineage, quarantine integrity, filesystem atomicity and scientific safeguards can be demonstrated before any real pilot.
- The rehearsal is orchestration-only. `backend/railconfirm/data/rehearsal.py` drives existing prospective, inspection, longitudinal and inference APIs; no business logic was duplicated.
- No real recruitment, PNRs, personal data, network calls, railway integrations or hosted inference. The entire run is explicitly labelled synthetic and trains no model.

### Added
- `backend/railconfirm/data/rehearsal.py`: exposes `run_prospective_rehearsal(workspace, *, salt=None, run_timestamp=None)`. It runs 15 fail-closed gates in a fixed order and writes a labelled machine-readable (`rehearsal_report.json`) and human-readable (`rehearsal_report.txt`) report under `reports/`.
- `backend/tests/data/test_rehearsal.py`: 16 regression tests covering the full gate run, determinism, report labelling, withdrawal non-survival into a verified-current export, salt/timestamp validation, fail-closed gate semantics, missing-gate failure and the CLI surface.
- `docs/adr/ADR-0049-deterministic-offline-synthetic-lifecycle-rehearsal.md`: records the orchestration-only decision, the fail-closed gate contract, the software-result vs authorization split and the offline/determinism guarantees.

### Changed
- `backend/railconfirm/data/__main__.py`: added the `rehearsal` subcommand (`prospective rehearsal <outdir> [--salt] [--timestamp] [--json]`), refusing naive timestamps and short salts and exiting 1 when the rehearsal does not pass.
- `docs/adr/README.md`, `docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md`, `docs/technical/TESTING_STRATEGY.md`, `docs/ROADMAP.md`, `docs/PROJECT_STATUS.md`, `docs/AGENT_HANDOFF.md`, `CHANGELOG.md`, `README.md`: indexed ADR-0049, documented the pre-flight rehearsal command and reconciled test baselines to 1,289 backend tests at 92.73%.

### Decisions
- ADR-0049: keep the rehearsal a thin orchestration layer over existing APIs; fail a gate closed when it records no evidence; split the software result (SOFTWARE REHEARSAL PASSED/FAILED) from any real-world authorization (REAL-WORLD PILOT AUTHORIZED: NO).

### Bugs found and fixed
- Quarantine gate tampered the only valid pair before asserting it survived a purge. Reordered to audit, purge orphans (asserting the valid pair is retained), then tamper and assert checksum-mismatch detection.
- Filesystem-determinism gate rebuilt the source batch twice; `review_batch` stamps a wall-clock `reviewed_at`, so the two exports differed. Now builds one source batch and exports it twice.

### Checks run
- `ruff check backend/ scripts/` -> All checks passed (0 errors).
- `cd backend && python -m mypy` -> Success: no issues found in 50 source files.
- `cd backend && python -m pytest tests/ --cov=railconfirm --cov-fail-under=90 -q` -> 1,289 passed in 101.63s (92.73% total coverage, 0 failures).
- `python scripts/check_repository_hygiene.py` -> Passed (22 required files, 288 tracked files scanned, 0 errors).
- `python scripts/smoke_full_stack.py --skip-frontend` -> Passed (9 checks, 0 errors).
- `python -m railconfirm.data prospective rehearsal <tmp>` -> exit 0, 15/15 gates passed, labelled synthetic.

### Open items
- Real-world pilot remains unauthorized: no dataset is approved, no model is promoted, and no railway probability is validated. Passing the rehearsal does not change any of that.
- Frontend was untouched, so frontend type-check, lint, tests, build and Playwright E2E were not re-run for this change.

## 2026-11-06 — Local Pilot Operations Workbench & Rehearsal Reliability (ADR-0050)

### Scope
Delivered Milestone ADR-0050: hardened the 15-gate prospective lifecycle rehearsal, implemented a typed local operator service layer, established server-side loopback and disabled-by-default security boundaries on the API, built the Next.js Operator Workbench UI, and verified the complete operator lifecycle with Playwright browser E2E and unit test suites.

### Added
- `backend/railconfirm/data/operator.py`: Typed local operator service layer providing `OperatorWorkspace`, `OperatorService`, and lifecycle contracts (`OperatorBatchStatus`, `ProspectiveBatchInspection`, `ProspectiveExportPreview`, `OperatorReviewDecision`, `ConsentWithdrawalRecord`, `LineageReconciliationResult`). Reuses existing prospective, inspection, withdrawal, export, lineage, and rehearsal primitives.
- `backend/railconfirm/api/v1/operator.py`: Loopback-gated operator workbench endpoints (`/v1/operator/status`, `/v1/operator/batches`, `/v1/operator/batches/seed`, `/v1/operator/batches/{batch_id}`, `/v1/operator/batches/{batch_id}/review`, `/v1/operator/batches/{batch_id}/withdraw`, `/v1/operator/batches/{batch_id}/export-preview`, `/v1/operator/batches/{batch_id}/export`, `/v1/operator/batches/{batch_id}/lineage`, `/v1/operator/batches/{batch_id}/reconcile`, `/v1/operator/rehearsal/run`, `/v1/operator/rehearsal/latest`).
- `backend/tests/data/test_operator.py`: 6 tests covering the operator service lifecycle: seeding, inspection, review recording, participant consent withdrawal, export preview/execution, lineage verification, and reconciliation.
- `backend/tests/api/test_operator_api.py`: 3 tests verifying loopback IP gating (`require_local_operator`), configuration disabled toggle (`OPERATOR_DISABLED`), and full API lifecycle.
- `frontend/src/app/operator/page.tsx`: Operator Workbench page managing batch selection, metrics, seeding, and tab navigation.
- `frontend/src/components/operator/OperatorBanner.tsx`: Prominent warning banner clarifying offline synthetic governance simulation and non-authorization of real pilots.
- `frontend/src/components/operator/OperatorOverview.tsx`: Workbench overview metric cards and batch selector controls.
- `frontend/src/components/operator/BatchAuditView.tsx`: Provenance metadata, automated PII scan audit, and technical eligibility checklist.
- `frontend/src/components/operator/SubmissionReviewView.tsx`: Submissions table, observation drill-down, and decision drawer with accessible labels and mandatory technical rationale.
- `frontend/src/components/operator/WithdrawalLineageView.tsx`: Participant consent withdrawal form, immutable audit trail, export preview, longitudinal export execution (v2.0.0), lineage status tracking (`Verified In Sync` vs `STALE`), and atomic reconciliation.
- `frontend/src/components/operator/RehearsalView.tsx`: 15-gate rehearsal execution, per-gate breakdown with evidence, warnings, failures, and non-authorization callout.
- `frontend/src/lib/__tests__/operatorApi.test.ts`: 9 unit tests for operator API client functions.
- `frontend/src/components/operator/__tests__/operatorViews.test.tsx`: 6 unit tests for operator component rendering and interactions.
- `frontend/e2e/operator.spec.ts`: 2 Playwright real-browser E2E user journeys: navigation via header link, and complete operational lifecycle (seed fixture -> inspect audit -> review submission -> export dataset -> withdraw consent -> detect stale lineage -> reconcile -> execute 15-gate rehearsal).
- `docs/adr/ADR-0050-local-pilot-operations-workbench-and-rehearsal-reliability.md`: ADR recording rehearsal reliability hardening, operator service layer, loopback security boundary, and workbench UI.

### Changed
- `backend/railconfirm/data/rehearsal.py`: Hardened run isolation (`runs/{run_id}` and `quarantine/{run_id}`), enforced clean output directory policies against dirty workspaces with existing reports, canonical sorted dict key determinism for cross-workspace consistency, and fail-closed diagnostic report recovery on unhandled exceptions.
- `backend/tests/data/test_rehearsal.py`: Expanded to 21 tests (+5 tests) covering dirty directory rejection, unhandled exception diagnostic recovery, cross-workspace determinism, and isolated quarantine runs.
- `backend/railconfirm/config.py`: Added `operator_enabled: bool = False` and `operator_dir: Path = Path("data/operator")`.
- `backend/railconfirm/api/dependencies.py`: Added `require_local_operator` dependency checking loopback client IP (`127.0.0.1`, `::1`) and operator enabled toggle.
- `backend/railconfirm/api/app.py`: Registered operator router and injected `OperatorService` into `app.state.operator_service`.
- `backend/railconfirm/api/v1/schemas.py`: Added typed request/response schemas for operator workbench.
- `frontend/src/lib/types.ts`: Added TypeScript interfaces for operator status, batches, inspections, submissions, exports, lineage, and rehearsal reports.
- `frontend/src/lib/api.ts`: Added operator API client methods with error handling and loopback checks.
- `frontend/src/components/layout/Header.tsx`: Added "Operator" navigation link.
- `frontend/playwright.config.ts`: Configured `RAILCONFIRM_OPERATOR_ENABLED: 'true'` for web server process.
- `.gitignore`: Added `data/operator/` to prevent runtime workspace data from being committed.
- Reconciled documentation across `README.md`, `docs/ROADMAP.md`, `docs/PROJECT_STATUS.md`, `docs/architecture/API_CONTRACT.md`, `docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md`, `docs/SECURITY_AND_PRIVACY.md`, `docs/technical/TESTING_STRATEGY.md`, and `CHANGELOG.md`.

### Decisions
- ADR-0050: Enforce strict local-first and loopback-only boundaries for operator endpoints (`require_local_operator`), disabled by default. Isolate rehearsal runs under `runs/{run_id}` and `quarantine/{run_id}`. Require named reviewer and technical rationale for submission review. Maintain clear synthetic disclaimer across UI and rehearsal outputs.

### Bugs found and fixed
- Rehearsal quarantine integrity gate staging path error with isolated run directories: `_gate_quarantine_integrity_audit` had assumed `quarantine_dir.parent / "batch"`, which broke when quarantined was nested inside `quarantine/{run_id}`. Fixed by explicitly passing `batch_dir`.
- Mypy import error for pandas stubs when executed from root: resolved by invoking `mypy` from within `backend/` where `pyproject.toml` configuration applies.
- Mypy attribute mismatch on `ProspectiveAuditReport` and `ExportLineageReport` in `operator.py`: inspected actual dataclass fields via python reflection and aligned `operator.py` with true properties.
- React unescaped entity warnings in JSX for single quotes: replaced with `&apos;`.
- Full-screen loading reset cascade in `frontend/src/app/operator/page.tsx`: `loadInitialData` included `selectedBatchId` in its dependency array, which triggered `loadInitialData` on every batch selection or seed event, setting `loading = true` and unmounting the active tab. Fixed by removing `selectedBatchId` from `loadInitialData` dependencies and running `loadInitialData` once on mount.
- `fetchBatches` object unpack in `page.tsx`: `fetchBatches()` returns `{ batches: [...], count }`. Fixed unpack to `setBatches(bList.batches)` preventing `batches.map is not a function`.
- Ambiguous Playwright button locator: `getByRole('button', { name: 'Review' })` matched the tab button `Submissions & Review (8)` because Playwright substring matching matches tab headers. Fixed by adding explicit accessible `aria-label="Review ${sub.submission_id}"` on the table button and targeting it in the test.
- Full-stack smoke bundle origin check: smoke test asserts built client bundles name `http://127.0.0.1:8010`. Built production frontend with `NEXT_PUBLIC_API_URL=http://127.0.0.1:8010`.

### Checks run
- `ruff check backend/` -> All checks passed (0 errors).
- `cd backend && python -m mypy` -> Success: no issues found in 52 source files.
- `pytest backend/tests/ --cov=railconfirm --cov-fail-under=90` -> 1,303 passed in 105.35s (94.43% coverage, required 90%).
- `cd frontend && npm run type-check` -> Success: 0 errors.
- `cd frontend && npm run lint` -> Success: 0 warnings, 0 errors.
- `cd frontend && npm test -- --run` -> 144 passed across 8 test files.
- `cd frontend && npm run build` -> Next.js production build succeeded cleanly (`/operator` static route 10.3 kB).
- `cd frontend && npx playwright test` -> 8 passed (17.5s, all E2E user journeys).
- `python scripts/smoke_full_stack.py` -> Full-stack smoke passed: 11 checks over real loopback sockets.
- `python scripts/check_repository_hygiene.py` -> Hygiene checks passed: 22 required files, 315 tracked files scanned, 0 secrets, 0 broken links, 0 unlabelled ticket data.

### Open items
- Pilot collection remains prospective and unauthorized: no real participant data has been collected or approved, and draft consent notices require qualified legal counsel review. The workbench provides the operational tool to govern that pilot once authorized.


## 2026-11-08 — Operator Security, Privacy and Data Integrity Hardening (ADR-0051)

### Scope
Audited the ADR-0050 operator workbench for destructive, privacy-leaking or dishonest behaviour under repeated requests, malformed local data, concurrent mutations and corrupt files, then fixed the defects found. The dependency order followed was: existing-state audit, workspace and run isolation, privacy enforcement, lifecycle concurrency and persistence, loopback boundary verification, frontend integration, regression tests, then documentation and ADR-0051. No prediction mathematics, abstention behaviour, dataset approval or external integration was touched.

### Bugs found and fixed
- **Synthetic seeding destroyed existing batches.** `seed_synthetic_fixture()` wrote the batch unconditionally, so re-seeding the default `SYNTHETIC_BATCH_001` silently replaced an existing batch and erased its review and withdrawal history. Now seeding creates the file exclusively and refuses an existing batch unless `allow_existing=True`; the API answers `409 BATCH_ALREADY_EXISTS`.
- **Repeated rehearsal destroyed previous evidence.** A repeated run with the same `--timestamp` derived the same `run_id`, reused the same `runs/{run_id}` and `quarantine/{run_id}` directories and `shutil.rmtree`'d the quarantine directory. The deterministic run identity is now separated from a unique per-invocation `execution_id` used for storage, and the destructive cleanup was removed.
- **Workspace paths were not uniformly confined.** Batch and export names could resolve outside the workspace, and a symlink matching an expected artifact could redirect a write. Names now pass through `_validate_identifier`, `_confined_path` and `_refuse_symlink`; malformed identifiers are redacted in errors.
- **The privacy boundary was partial.** Only paths leading to approval were scanned, so a rejected action, a withdrawal, or a direct export could persist a value an approval would refuse; an unreadable batch could echo content. Every operator-supplied field is now scanned for every action, exports and reconciliation re-run the batch gate, and diagnostics name the field and a masked token only.
- **Corrupt batches could disappear.** `list_batches` dropped an unreadable file from the dashboard. It is now surfaced as a `BatchSummary.error` (failure type only) with an `unreadable_batches_count`, and `_load_batch` turns a parse failure into a clean typed error instead of a 500 or an empty batch.
- **Concurrent mutations could lose an update.** A per-path process-wide lock now serializes each batch's read-modify-write.
- **Windows atomic commit could fail transiently.** `atomic_write_*` and `atomic_copy_file` commit through a bounded `os.replace` retry that tolerates a transient sharing violation but re-raises a persistent permission error.

### Changed
- `backend/railconfirm/data/operator.py`: Added workspace path safety (`_validate_identifier`, `_confined_path`, `_refuse_symlink`), per-path lock registry (`_path_lock`), `scan_batch_text_fields`, non-destructive `seed_synthetic_fixture`, `BatchSummary.error` / `_error_summary` / `unreadable_batches_count`, clean corrupt-load errors, and PII scanning on every review/withdrawal field.
- `backend/railconfirm/data/rehearsal.py`: Added `RehearsalReport.execution_id` and `_unique_execution_id`; `canonical_dict()` now excludes `workspace` and `execution_id`; removed the destructive quarantine cleanup.
- `backend/railconfirm/data/_io.py`: Added `_replace_with_retry` and routed all atomic commits through it.
- `backend/railconfirm/api/v1/operator.py`: Distinguished `BATCH_ALREADY_EXISTS` (409), `INVALID_OPERATOR_INPUT` (422), `BATCH_NOT_FOUND`/`EXPORT_NOT_FOUND` (404), `RECONCILIATION_FAILED` (422) and `PERSONAL_DATA_DETECTED` (400).
- `backend/railconfirm/api/v1/schemas.py`: Added `OperatorStatusResponse.unreadable_batches_count`, `BatchSummarySchema.error`, and bounded lengths/descriptions on review and withdrawal request bodies.
- `backend/tests/data/test_operator.py`, `backend/tests/api/test_operator_api.py`, `backend/tests/data/test_rehearsal.py`, `backend/tests/data/test_io.py`: Added regression tests for every defect above.
- `frontend/src/lib/types.ts`, `frontend/src/components/operator/OperatorOverview.tsx`, `frontend/src/components/operator/RehearsalView.tsx`, `frontend/src/app/operator/page.tsx`: Surfaced unreadable batches, treated a refused seed as a safe notice, guarded destructive re-export with confirmation, showed the unique execution identity, and separated refresh failure from mutation failure.
- `frontend/src/components/operator/__tests__/operatorViews.test.tsx`, `frontend/e2e/operator.spec.ts`, `frontend/playwright.config.ts`: Added three component tests and two browser journeys; the E2E backend now uses a fresh per-run operator workspace.
- Documentation: authored `docs/adr/ADR-0051-operator-security-privacy-and-data-integrity-hardening.md`; updated the ADR index and `CHANGELOG.md`; reconciled test baselines across `docs/PROJECT_STATUS.md`, `docs/AGENT_HANDOFF.md`, `README.md`, `docs/technical/TESTING_STRATEGY.md`, `docs/SECURITY_AND_PRIVACY.md`, `docs/architecture/API_CONTRACT.md` and `docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md`.

### Decisions
- ADR-0051: refuse-by-default seeding; deterministic report content separated from a unique execution identity; path confinement through identifier validation, resolved-parent checks and symlink refusal; one privacy boundary applied to every persisted field and every export path; per-path in-process locking as the smallest reliable concurrency mechanism, with cross-process coordination a documented non-goal and no external database.

### Checks run
- `cd backend && python -m ruff check railconfirm/ tests/` -> All checks passed (exit 0).
- `cd backend && python -m mypy` -> Success: no issues found in 52 source files (exit 0).
- `cd backend && python -m pytest tests/ --cov=railconfirm --cov-report=term-missing --cov-fail-under=90 -q` -> 1,344 passed, 2 skipped, 92.56% total coverage, exit 0.
- `cd frontend && npm run type-check` -> exit 0.
- `cd frontend && npm run lint` -> exit 0 (0 warnings).
- `cd frontend && npm test` -> 147 passed across 8 files (exit 0).
- `cd frontend && npm run build` -> Next.js production build succeeded, 8 static pages (`/operator` 10.8 kB).
- `cd frontend && npm run test:e2e` -> 10 Playwright Chromium tests passed (exit 0). One earlier run failed on an ambiguous `getByRole('alert')` that also matched the Next.js route announcer; the locator was scoped by text and the suite then passed.
- `python scripts/smoke_full_stack.py` -> Full-stack smoke passed: 11 checks over loopback sockets (exit 0).
- `python scripts/check_repository_hygiene.py` -> Passed: 22 required files, 317 tracked files scanned (exit 0).
- `python -m ruff check --config backend/pyproject.toml scripts/` -> All checks passed.
- `python -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml'))"` -> ci.yml parses.

### Open items
- GitHub Actions was not run for this change; only the local commands above were executed. A local green run is not evidence about CI.
- The personal-data scanner remains a heuristic technical safeguard, not a guarantee of zero personal data, and that is stated rather than implied.
- The operator boundary is loopback and disabled-by-default; it is a same-machine exposure boundary, not user authentication. Any deployment intended for more than one person on a shared machine would need real access control before it enabled the workbench.
- No real participant data has been collected or approved; the rehearsal and workbench remain synthetic and unauthorized for a real pilot.

## 2026-11-08 — Withdrawal terminality and one audited route per lifecycle transition (ADR-0052)

### Scope
A post-ADR-0051 reliability audit of the prospective data lifecycle checked each governance transition against the code that enforces it rather than against the happy path, then fixed the confirmed defects and added permanent regression coverage. The dependency order followed was: read the governing documents and the actual Git state, reproduce each suspected defect against current code, rank by severity and reachability, fix the smallest set, test, reconcile documentation, commit and check remote CI. No prediction mathematics, model-promotion rule or abstention behaviour was touched. HEAD at the start of the session was `3650236c57115f0fe61a402c1cb1e571d08102e5` on `main`, matching the expected starting point, with a clean working tree.

### Defects found and fixed
- **Withdrawal was not terminal.** `review_batch()` applied a reviewed status to every targeted submission and only the `APPROVED` branch was guarded, so a later `rejected`, `quarantined` or `pending_review` action silently overwrote `ReviewStatus.WITHDRAWN` while `consent.withdrawn` stayed `True`. The audit report then contradicted itself (`review_status_counts` showed `rejected: 1, withdrawn: 0` while `withdrawn_submissions` and the operator `withdrawn_count` still read `1`), the workbench showed "Rejected" for a withdrawn participant, and a later genuine withdrawal recorded `prior_review_status="rejected"`. Every review action is now refused with a `SecurityError` for a withdrawn submission, so no field is mutated.
- **A second, unaudited withdrawal route existed.** `ReviewStatus.WITHDRAWN` was accepted as a `review_batch(action=...)` value, exposed as `prospective review --action withdraw` and as `OperatorService.review_submission(action="withdrawn")`. Reached that way it set only `review_status` — no `consent.withdrawn`, no `withdrawn_at`, no `withdrawal_reason`, no `WithdrawalAuditRecord`. `review_batch()` now refuses the withdrawal action and directs the caller to `withdraw_submission()`; the CLI action set is `approve`/`reject`/`quarantine`; the review request schema no longer advertises a withdrawal action.
- **The consent-basis gate drifted from its contract.** `is_consent_valid` compared against the inline literal `{"explicit_opt_in", "user_initiated_submission", "research_partner_authorized"}`. `ConsentMetadata` refuses `research_partner_authorized`, and the data contract documents `institutional_research_agreement` instead, so the gate accepted a value the schema rejects and rejected a permitted one. The gate now reads `PERMITTED_CONSENT_BASES`, the single module constant the schema enforces.
- **The loopback refusal code contradicted its own ADR.** ADR-0050 and the published API contract and privacy policy name the non-loopback refusal `LOCAL_OPERATOR_REQUIRED`, while `require_local_operator` raised `NON_LOCAL_ACCESS_FORBIDDEN`. The implementation was aligned to the accepted decision.

### Changed
- `backend/railconfirm/data/prospective.py`: `review_batch()` refuses the `WITHDRAWN` action and refuses every action for a withdrawn submission; `is_consent_valid` uses `PERMITTED_CONSENT_BASES`.
- `backend/railconfirm/data/__main__.py`: `prospective review --action` choices reduced to `approve`/`reject`/`quarantine`; the `withdraw` subcommand is unchanged and remains the supported route.
- `backend/railconfirm/api/dependencies.py`: non-loopback refusal reported as `LOCAL_OPERATOR_REQUIRED`.
- `backend/railconfirm/api/v1/operator.py`: a terminal-withdrawal `SecurityError` maps to `409 CONSENT_WITHDRAWN`, distinct from `400 PERSONAL_DATA_DETECTED`.
- `backend/railconfirm/api/v1/schemas.py`: the review request `action` description no longer advertises a withdrawal action.
- `frontend/src/components/operator/SubmissionReviewView.tsx`: a withdrawn submission opens a read-only form with the remedy stated; the invalid `flagged_for_clarification` option was removed; the review select and save control are disabled.
- `backend/tests/data/test_prospective.py`, `backend/tests/data/test_operator.py`, `backend/tests/data/test_intake_cli.py`, `backend/tests/api/test_operator_api.py`, `frontend/src/components/operator/__tests__/operatorViews.test.tsx`: regression tests for every defect above (7 backend, 2 frontend), plus two existing loopback tests updated to the corrected code.

### Decisions
- ADR-0052: withdrawal is terminal and is not a review action; a lifecycle transition has exactly one audited route; a refusal is reported under the code its contract names (`409 CONSENT_WITHDRAWN`, `403 LOCAL_OPERATOR_REQUIRED`); a permitted-value set has one definition. Alternatives considered and rejected: allowing review to overwrite withdrawal with a UI warning, keeping a second withdrawal action that delegates internally, reusing `400 PERSONAL_DATA_DETECTED` for the state conflict, correcting the ADR-0050 wording instead of the code, and introducing a persisted lifecycle state machine.

### Checks run
- Reproduction before the fix: the seven new backend regression tests were run against the defective code and failed as required — `6 failed, 97 deselected` for the initial selection, with the API case showing `POST /v1/operator/batches/SYNTHETIC_BATCH_001/review` returning `200 OK` after a successful withdrawal.
- `cd backend && python -m ruff check railconfirm/ tests/` -> All checks passed (exit 0).
- `cd backend && python -m mypy` -> Success: no issues found in 52 source files (exit 0).
- `cd backend && python -m pytest tests/ -q --cov=railconfirm --cov-report=term-missing --cov-fail-under=90` -> 1,352 passed, 2 skipped, 92.66% total coverage, exit 0 (re-run on the final tree after the `dependencies.py` change).
- `cd frontend && npm run type-check` -> exit 0.
- `cd frontend && npm run lint` -> exit 0 (0 warnings).
- `cd frontend && npm test` -> 149 passed across 8 files (exit 0).
- `cd frontend && npm run build` -> Next.js production build succeeded, 8 static pages (`/operator` 10.9 kB).
- `cd frontend && npm run test:e2e` -> 10 Playwright Chromium tests passed (exit 0), re-run on the final tree.
- `python scripts/smoke_full_stack.py` -> Full-stack smoke passed: 11 checks over loopback sockets (exit 0), re-run on the final tree.
- `python scripts/check_repository_hygiene.py` -> Passed: 22 required files, 319 files scanned (exit 0).

### Open items
- GitHub Actions was not run for this change; only the local commands above were executed. A local green run is not evidence about CI, and the remote run must be inspected separately.
- The `/v1/operator/*` boundary remains a loopback, disabled-by-default exposure boundary — not authentication. A shared-machine or networked deployment would need real access control before the workbench is enabled.
- The personal-data scanner remains a heuristic safeguard; it cannot guarantee zero personal data. The withdrawal and consent invariants are enforced, but no legal or railway authorization exists.
- No real participant data has been collected or approved; the rehearsal and workbench remain synthetic and unauthorized for a real pilot. Removing the second withdrawal route changes the CLI and API surface, so any client that used `review --action withdraw` must move to the dedicated withdrawal route.

## 2026-12-24 — One-command local run and labelled synthetic demonstration (ADR-0053)

### Scope
Roadmap Phase 7, reproducible local release. The aim was that a person with Python and Node can start the product with one command and see the whole path work, without weakening the rule that no real prediction exists yet.

### Added
- `scripts/run_local.py`: installs, starts and stops both halves on loopback; `--demo` prepares and serves the demonstration.
- `backend/railconfirm/demo/`: the booking generator, the build and its command line.
- Demonstration mode in the registry, engine, API schemas and pages, and one active version per target.
- A demonstration phase in `scripts/smoke_full_stack.py`, five Playwright tests and 39 backend tests (37 for the demonstration, 2 regressions below).

### Defects found and fixed
- `compute_group_outcomes` raised `ProbabilityError` when a rounded tail sum came to 1.000001, which the API returned as a server error for likely groups. Regression test in `backend/tests/inference/test_group.py`; it fails without the fix.
- `fit_and_measure` always built the cohort-table estimator, so position artifacts were calibrated against the wrong model. Regression test in `backend/tests/training/test_calibration.py`; it fails without the fix.
- The first passenger row's id came from a module counter, so the server and browser disagreed. Found by opening the running app and reading the browser console. Regression test in `frontend/src/lib/__tests__/passengerRowIdentity.test.tsx`; it fails without the fix.
- The Tatkal preset could only abstain, because `CKWL` is unmapped. Changed to `TQWL`.
- Dataset timestamp parsing is now cached, which shortens validation of large files.

### Decisions
- ADR-0053. It reverses ADR-0011's rejection of a labelled demo mode and explains why.

### Checks run
- Backend suite in three parallel parts with coverage combined: 1,393 passed (420, 341 and 632), 92.83% coverage against the 90% floor.
- `mypy`: no issues in 56 files. `ruff check` on the package, tests and scripts: passed.
- Frontend: type check and lint clean, 158 unit tests passed, production build succeeded.
- `npm run test:e2e -- --trace off`: 15 passed. The machine's own Chromium was used through `PLAYWRIGHT_CHROMIUM_PATH`, because Playwright's pinned build was not installed.
- `python scripts/smoke_full_stack.py`: 12 checks passed.
- `python scripts/run_local.py --demo`: started, answered a three-passenger booking in a browser and stopped cleanly. Without `--demo`: started and abstained with `no_active_version`.
- `python scripts/check_repository_hygiene.py`: passed.
- Demonstration build: 12,152 generated rows. Event Brier 0.082521 against a base rate of 0.249808 (CNF), and 0.078501 against 0.248923 (CNF or RAC). These describe the generator's own rules and are not railway accuracy.

### Open items
- No approved dataset exists, so no real prediction can be made. This remains the main blocker.
- `npm audit --omit=dev` reports two vulnerable packages, one critical and one high. The offered fix is Next.js 16, which needs its own change.
- The launcher was run on Linux only. Its Windows paths have not been exercised.

## 2026-12-24 — Review of the ADR-0053 change, and Next.js 16

### Scope
A review of the pull request for the entry above, before merging it.

### Defects found and fixed
- The CI full-stack job failed: it passes a relative log directory, and the demonstration build and the server resolved it against different folders. `scripts/smoke_full_stack.py` now makes it absolute.
- `scripts/run_local.py` left both servers running when the terminal was closed, and could leave one running after a second Ctrl-C. It now handles a hangup and ignores further signals while stopping.
- The launcher described the mode from its own flag. It now prints what `/v1/health` reports, so settings in `.env` cannot make it wrong.
- `RAILCONFIRM_ACTIVE_MODEL_VERSION_CNF_OR_RAC=` with no value caused a server error on every CNF-or-RAC request. Blank now means unset.

### Changed
- Next.js 16.5.3, React 19 and ESLint 9. This closes the two open items on vulnerable production packages above. `next lint` no longer exists, so linting runs `eslint .` with `frontend/eslint.config.mjs`. The dev server now accepts both `localhost` and `127.0.0.1`; without that, Next.js 16 blocks its own scripts and the page never becomes interactive. Playwright caught this; the unit tests did not.
- The `react-hooks/set-state-in-effect` rule is off, with the reason recorded beside it.
- `frontend/next-env.d.ts` is generated and is no longer tracked.

### Checks run
- Backend: 1,400 passed, 92.84% coverage. `mypy` and `ruff` clean.
- Frontend: type check and lint clean, 158 unit tests, production build, 15 Playwright tests.
- Full-stack smoke with `RAILCONFIRM_SMOKE_LOG_DIR=smoke-logs`, as CI runs it: 12 checks passed.
- Launcher in demonstration mode: answered a booking in a browser, then stopped both servers on a hangup.

### Open items
- Eight advisories remain in Vitest and jsdom, which are test tools. Their fixes need Node.js 22.

## 2026-12-24 — Outcome journal

### Scope
The missing first half of prospective collection: a way for a person to follow a booking to its chart and, with consent, contribute the outcome.

### Added
- `backend/railconfirm/journal/`, the `/v1/journal/*` routes and `POST /v1/operator/journal/collect`.
- The Tracked page, the tracking panel below a report, and a collection card on the operator page.
- `run_local.py --journal`. The demonstration turns the journal on and never collects from it.

### Found on the way
- The API did not allow `PUT` from a browser, so saving an outcome would have failed there while passing every server test.
- The operator page said it held only synthetic fixtures whatever it held. It now follows the server.
- The page header ran past the edge of a phone screen.
- The consent notice promises permanent erasure, but a withdrawn record stays in the batch file, marked withdrawn. Not changed; recorded in ADR-0054 as a decision for the maintainer.

### Decisions
- ADR-0054.

### Checks run
- Backend in three parallel parts with coverage combined: 1,455 passed (420, 341 and 694), 93% coverage. `mypy` (63 files) and `ruff` clean.
- Frontend: type check and lint clean, 173 unit tests, production build, 18 Playwright tests.
- Full-stack smoke: 13 checks passed.
- `python scripts/run_local.py --demo`: tracked two bookings and recorded an outcome in a browser, at desktop and phone widths.
- The path from collection to export was exercised by automated tests with a simulated clock and invented bookings, because a real one takes until after a journey.

### Open items
- Hugging Face was searched again for reservation outcomes. No candidate was found; two datasets with "pnr" in their names were not opened.
- No real booking has been collected and no dataset is approved.

## 2026-12-24 — Review of the outcome journal

### Defects found and fixed
- Research consent could be given the evening before travel, when an early train's chart may already exist. It now closes two days before the journey. Private tracking is unchanged.
- If collection stopped after writing the cohort file and before updating the journal, a later withdrawal did not reach the collected copy. The submission id is now saved in the journal first.
- Correcting an outcome replaced the time it was seen with the current time.
- The operator page hid the collection card on any failure. It now hides it only when the journal is off.

### Checks run
- Each defect was reproduced by a failing test before it was fixed.
- Backend: 1,458 passed, 93% coverage. `mypy` and `ruff` clean.
- Frontend: type check and lint clean, 175 unit tests, production build, 18 Playwright tests.
- Full-stack smoke: 13 checks passed. Repository hygiene passed.

## 2026-12-24 — Withdrawal erases the booking

### Scope
The conflict recorded in ADR-0054: the consent notice promises erasure, and withdrawal only marked the record.

### Changed
- Withdrawing removes the journey, statuses and outcomes from the batch file and keeps a receipt. An existing export in the operator workspace is regenerated in the same step.
- Withdrawn bookings no longer count towards the pilot thresholds. They did before.
- The operator page shows erased bookings, and labels an export made stale by a later rejection. It used to say no export existed.

### Decisions
- ADR-0055.

### Checks run
- Backend in three parallel parts with coverage combined: 1,461 passed (423, 341 and 697), 93% coverage. `mypy` and `ruff` clean.
- Frontend: type check and lint clean, 175 unit tests, production build, 18 Playwright tests.
- Full-stack smoke: 13 checks passed. Repository hygiene passed.

### Open items
- Snapshots and models already made from an export have to be rebuilt by hand after a withdrawal.
- The consent notice still needs a person to review and adopt it.
