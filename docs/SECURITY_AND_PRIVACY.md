# Security and privacy baseline

Status: policy draft for design and implementation.

## Data minimization

The predictor does not require passenger names. Collect only the journey, ticket status and other fields necessary for a documented purpose. Treat PNRs and combinations of travel dates/routes as sensitive linkable data even if names are absent.

## PNR handling

Before live tracking is enabled:
- Verify the source's authorization, contract and permitted purposes.
- Explain to users what is fetched and what is stored.
- Encrypt retained identifiers and restrict access.
- Keep raw PNRs out of URLs, browser analytics, logs, traces and error reports.
- Prefer an internal random tracking ID for application routes.
- Set a retention period and deletion behavior.
- Define who can access the data and how access is audited.
- Confirm whether provider output may be persisted or used for model training.

## Secrets

- Never commit API keys, access tokens, database URLs with credentials or private provider responses.
- Use environment variables locally and a secrets manager in deployment.
- Keep `.env.example` value-free.
- Rotate exposed credentials and invalidate them immediately.
- Use least-privilege credentials and separate development from production.

## External inputs

Validate train identifiers, dates, statuses, provider responses and event data. Bound payload sizes, retries and timeouts. Treat external news text and provider fields as untrusted data. Do not execute instructions contained in retrieved content.

## Logging and observability

Log operational identifiers and errors only when necessary. Redact PNRs, tokens, passenger data and provider payloads. Review telemetry before adding third-party analytics.

## Data retention and deletion

Define retention by data category: temporary request, user tracking record, de-identified observation, research feature table, verified outcome and operational log. An expired ticket should not remain identifiable indefinitely by default. A derived research record may only be retained if the source terms and applicable obligations permit it and re-identification risk has been considered.

## Prediction history (ADR-0012)

This is the one feature that can store submitted ticket data, so it is stated explicitly.

- **What:** the internal prediction id (a random UUID), the served report — journey number
  and date, boarding/destination codes, class, quota, each passenger's as-booked and latest
  observed status strings, the estimated or abstained outcomes, `model_version`,
  `registry_status`, `evidence_coverage`, `feature_schema_version`, limitations — plus
  `recorded_at` and `expires_at`.
- **Why:** so a user can reopen the report they were shown and compare it with the chart
  later. Nothing else consumes it; there is no analytics, no account, no sync.
- **Where:** one SQLite file, `data/storage/predictions.sqlite3`, Git-ignored along with
  its `-wal`/`-shm` siblings. It never leaves the machine unless the operator copies it.
- **Who can access:** anything running as the same OS user that can read that file. The
  API has no authentication, so a reachable server also exposes any stored id — which is
  why this build is local-first (ADR-0007) and why history is off by default.
- **Retention:** `RAILCONFIRM_PREDICTION_RETENTION_DAYS`, minimum 1 day, default 30. An
  expired id stops resolving immediately; `purge_expired()` removes the rows.
- **Deletion:** `DELETE /v1/predictions/{id}` removes one kept report immediately
  (ADR-0015, ADR-0040). An expired report answers the same 404 as an unknown id; its row is
  cleared without confirming it existed. There is no authenticated user to scope deletion to,
  so history remains local-first and off by default. Deleting the whole SQLite file removes
  every stored report when history is disabled or the server is stopped.
- **Third-party sharing:** none. No network call sends stored data anywhere, and the
  request path makes no third-party request at all (ADR-0007).
- **Not collected, enforced at the write:** passenger names, PNRs and other personal
  identifiers. `DENIED_KEYS` blocks a set of key names at any nesting depth and a
  PNR-shaped 10-digit value is refused, so a future field cannot start being stored by
  oversight. Passenger names are absent from the domain model itself (ADR-0005).
- **Identifiability:** a journey number, date, class and quota plus a waitlist position is
  linkable data. A stored report is therefore treated as sensitive under the same rules as
  a PNR record even though no PNR is present, and the retention floor exists for that
  reason rather than for disk hygiene.

## Outcome journal (ADR-0054)

Off by default. When it is on, a person can track a booking until its chart is known.

| Question | Answer |
|---|---|
| What is stored | Train, date, stations, class, quota, statuses with times, the estimate given at the start, the outcome, and any consent. No names, no PNR, no free text |
| Why | To compare an estimate with what happened and, only with consent, to build the outcome data the project lacks |
| Who can read it | Anyone using the machine. The routes refuse other machines, but there are no accounts |
| How long | Until 60 days after the journey by default (14 to 365), or until deleted |
| Where it goes | Nowhere, unless the person consented and an operator collects it into the local review workspace. No third party receives it |
| How to withdraw | From the Tracked page. After the retention date, give an operator the submission identifier |

- A status that is not a readable CNF, RAC or WL code is refused and not repeated, so a name or PNR typed there is neither stored nor logged.
- Contribution stays closed until `RAILCONFIRM_CONSENT_NOTICE_REVIEWED_BY` names a person. Setting it is a statement that they reviewed the notice, not a technical switch.
- Withdrawal removes the booking from every export in the workspace. The cohort batch keeps the record, marked withdrawn. The draft notice promises permanent erasure, so this difference has to be resolved before the notice is adopted.
- `secure_delete` is on, with the same limits as for prediction history: side files and disk snapshots can hold older bytes.

## Research exports

Research datasets should be de-identified and access-controlled. Remove raw PNRs and passenger names. Preserve source IDs, sampling methodology and transformation version without exposing credentials or private data. Small subgroup metrics may also reveal information and should be aggregated appropriately.

## Local operator workbench and loopback security boundary (ADR-0050, ADR-0051)

The operator workbench (`/v1/operator/*` and `frontend/src/app/operator/`) is a local-only administrative governance environment. It is **not** a public participant collection portal.

- **Disabled by Default:** `RAILCONFIRM_OPERATOR_ENABLED` defaults to `false`. When disabled, the server returns `403 OPERATOR_DISABLED` for all operator routes.
- **Strict Server-Side Loopback Gating:** The `require_local_operator` FastAPI dependency inspects `request.client.host`. If the request originates from any IP other than `127.0.0.1` or `::1`, it is immediately rejected with `403 LOCAL_OPERATOR_REQUIRED`. This boundary cannot be bypassed by client headers.
- **Local Directory Isolation:** Runtime batches, reviews, exports, and rehearsal outputs live under `data/operator/`, which is Git-ignored.
- **Mandatory PII Pre-Scan:** Automated regex scanning (`scan_for_personal_data`) inspects all prospective batch files for PNR patterns, emails, phone numbers, and passenger names before persistence or display.
- **Cryptographic Pseudonymization:** All submission identifiers and booking groups are pseudonymized via salted HMAC-SHA256 (`anon_*`). Raw ticket identifiers are never retained.
- **Consent Withdrawal & Stale Lineage:** Under Digital Personal Data Protection (DPDP) principles, participant consent may be withdrawn at any time. A withdrawal immediately excludes the submission from future exports, marks existing exports as stale (`STALE: Withdrawn Records Present`), and enables atomic reconciliation to purge withdrawn rows.
- **Synthetic Demonstration Boundary (ADR-0053):** the demonstration dataset is generated and contains no person's booking. The launcher binds loopback only and keeps demonstration history under `data/demo/`, apart from `data/storage/`. What a visitor types into the form is still their own journey, and a kept report is still linkable data.
- **Synthetic Rehearsal Boundary:** Rehearsal outcomes operate strictly on synthetic fixtures. Rehearsal success proves software path integrity only and does **not** authorize a live pilot or real data collection.
- **Draft Notice Legal Prerequisite:** The participant consent notice (v2026.1) is a draft that requires qualified legal counsel review before any actual participant recruitment can begin.

### Hardening boundaries (ADR-0051)

ADR-0051 turned the workbench boundaries above into enforced invariants and closed gaps found by reviewing the running code.

- **Loopback is an exposure boundary, not authentication.** Binding the workbench to `127.0.0.1`/`::1` limits who can reach it to the same machine, but it is **not** a user identity check. Any local process, script or browser extension running as the same OS user can call the operator routes. Treat loopback gating as defence-in-depth for a single-user local tool, not as access control for shared or multi-user hosts; a networked deployment would require real authentication that this build does not have.
- **One privacy boundary over every persisted field and every export path.** Personal-data scanning is applied uniformly rather than at a single entry point. Reviewer id and review rationale are scanned for every lifecycle action (review, withdrawal, reconcile), and every export path re-scans its rows before writing. A refused field returns `400 PERSONAL_DATA_DETECTED` and nothing is persisted; the check is heuristic, so it reduces but does not eliminate the risk of personal data being stored.
- **Non-destructive fixtures, separated identity.** Seeding an isolated synthetic batch no longer overwrites or deletes a pre-existing batch: a collision returns `409 BATCH_ALREADY_EXISTS`. Rehearsal report content stays deterministic (a stable `run_id`), while each invocation is written under a unique `execution_id` (`runs/{execution_id}`, `quarantine/{execution_id}`), so repeated runs neither destroy prior evidence nor reuse a directory. The canonical report excludes `workspace` and `execution_id` so the content hash remains reproducible.
- **Workspace path confinement.** Every identifier that becomes a path segment is validated and refused if it escapes the operator root (`_validate_identifier`, `_confined_path`), and symlinked targets are refused (`_refuse_symlink`). This prevents a crafted `batch_id` from writing outside `data/operator/`.
- **Corrupt inputs stay visible.** An unreadable batch is surfaced rather than silently dropped: it appears in listings with a typed `error`, is counted by `unreadable_batches_count` on `/v1/operator/status`, and a single-file read returns `404 BATCH_NOT_FOUND` instead of a fabricated summary.
- **Reliable mutations under concurrency and crashes.** State changes take a per-path process-wide re-entrant lock (`_LOCK_REGISTRY` / `_path_lock`), so concurrent review/withdraw calls cannot lose an update, and all persistence writes go through an atomic replace with a bounded retry (`_replace_with_retry`) so a transient Windows file-lock hiccup (error 5) does not corrupt state. Two limits are explicit: the lock is per-process (a second process is not coordinated), and the retry is bounded.

### Consent and withdrawal invariants (ADR-0052)

- **Withdrawal is terminal.** A participant's withdrawal is a consent fact, not a review preference. Once `consent.withdrawn` is set or `review_status` is `WITHDRAWN`, every review action (`approved`, `rejected`, `quarantined`, `pending_review`) is refused with a `SecurityError`, and the API reports it as `409 CONSENT_WITHDRAWN`. No later decision can overwrite the withdrawal, and the audit surfaces stay mutually consistent. A repeated withdrawal remains idempotent: it keeps the original `withdrawn_at` and appends its own audit record.
- **One audited route per transition.** `review_batch()` refuses `ReviewStatus.WITHDRAWN`; `withdraw_submission()` (CLI `prospective withdraw`, API `POST /v1/operator/batches/{id}/withdraw`) is the only path that writes the consent metadata and the `WithdrawalAuditRecord`. A withdrawal cannot be recorded without that evidence.
- **Codes match the published contract.** The non-loopback refusal is `403 LOCAL_OPERATOR_REQUIRED`, and the terminal-withdrawal conflict is `409 CONSENT_WITHDRAWN`, distinct from the `400 PERSONAL_DATA_DETECTED` used for contaminated input.
- **One definition per permitted set.** The consent-basis gate reads the same `PERMITTED_CONSENT_BASES` constant the schema enforces, so a gate and a specification cannot drift apart.

## Incident response

If a credential, PNR or private provider output is accidentally committed:
1. Revoke/rotate the credential or disable access as appropriate.
2. Remove the sensitive content from active files and stop further distribution.
3. Assess repository history and downstream copies; deleting the latest file alone does not erase history.
4. Follow relevant provider and legal notification requirements.
5. Record the incident and corrective action without repeating the secret.

## Release checklist

- [ ] No secrets or real PNRs in repository.
- [ ] Input validation and rate limits are in place.
- [ ] Tracking uses an approved provider and documented purpose.
- [ ] Retention and deletion are implemented and tested.
- [ ] Logs and monitoring are redacted.
- [ ] Public copy identifies predictions as estimates.
- [ ] Unsupported or stale data can trigger an abstention response.
