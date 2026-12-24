# ADR-0053: Labelled Synthetic Demonstration and One-Command Local Run

- **Status:** Accepted. Reverses one rejected alternative in ADR-0011 and narrows one rule in ADR-0009; see "What this changes in earlier records".
- **Date:** 2026-12-24
- **Decision owner:** Project maintainers
- **Related:** ADR-0005, ADR-0007, ADR-0009, ADR-0011, ADR-0012, ADR-0017, ADR-0020, ADR-0027, ADR-0041, ADR-0042, docs/architecture/API_CONTRACT.md, docs/product/MVP_ACCEPTANCE.md

## Context

Roadmap Phase 7 asks for a reproducible local release. The pieces existed, but a person who cloned the repository could not see the product work:

1. No dataset is approved, so every prediction abstains. The result page, group outcomes, calibration text and history could only be seen with numbers by hand-editing an artifact's `is_synthetic` flag to `false`. ADR-0011 records that this edit is undetectable. The only route to a working screen was therefore the one that falsifies provenance.
2. Starting the application took two terminals, two installs, a CORS setting and a build-time URL that had to agree.
3. An artifact answers one target, but one setting named the active version, so a server could never answer both questions the form offers.

ADR-0011 rejected serving a synthetic artifact in a labelled demo mode: "a plausible percentage on a railway page is the failure mode AGENTS.md names, and a label a reader cannot see is not a control." AGENTS.md also allows a third outcome beside reporting the limitation and abstaining: labelling the output "as a non-production demonstration". `MVP_ACCEPTANCE.md` permits a demonstration whose numbers are "labelled as illustrative test data". The objection is therefore about whether the label can be missed. That is what this decision has to answer.

## Decision

1. **A demonstration is its own state, never a weaker form of approval.** Artifacts gain the promotion value `synthetic_demonstration`, and the registry gains the status `demonstration`. It is not `ready`, and `/v1/health` keeps `model_available: false`.

2. **It is off by default and exclusive.** Only `RAILCONFIRM_DEMO_MODE=true` serves such an artifact, and the artifact must also declare `is_synthetic`, carry a version beginning `demo_`, and have passed the training gate. A demonstration server refuses real artifacts. An ordinary server refuses demonstration artifacts. One server never mixes the two.

3. **The permission comes from the registry, not the file.** The estimator still refuses synthetic provenance unless the registry, in demonstration mode, marks it. An edited file cannot grant itself the right to answer.

4. **The label travels with the number.** Each response carries `is_demonstration`, `demonstration_notice`, a `demo_` version, the notice as its first limitation, and a `basis` beginning `synthetic=true`. Stored and exported reports keep all of these because they keep the response. The page shows a banner on every route, a notice above the report, and a "Synthetic data" badge beside each passenger's figure and the group figures.

5. **The data is generated and says so.** `python -m railconfirm.demo build` writes a seeded, invented set of bookings with every row marked `is_synthetic`, on train numbers 90001–90005, and runs it through the existing validator, manifest, gate, comparison, fitting and calibration code. The manifest records that a generator made the decision with no human review, and prohibits publishing its metrics or deploying it commercially. Output goes to the ignored `data/demo/` directory; no generated dataset or artifact is committed.

6. **Each target can name its own artifact.** `RAILCONFIRM_ACTIVE_MODEL_VERSION_CNF_OR_RAC` is optional. Unset, the main version is tried and its declared target decides, as before.

7. **One command runs the product.** `python scripts/run_local.py` creates the environment if needed, installs both halves, starts them on loopback with matching settings and stops both on Ctrl-C. `--demo` builds the demonstration first and keeps its state under `data/demo/`. Without `--demo` the product abstains.

## What this changes in earlier records

- **ADR-0011**, "Alternatives considered", rejected a labelled demo mode. That rejection is reversed for a server started in demonstration mode. Its reasoning set the requirements in points 2 to 4.
- **ADR-0009** states that a synthetic artifact "cannot serve estimates regardless of its promotion state". That stays true of every ordinary server.
- **ADR-0042** describes the presets. The Tatkal preset previously used `CKWL`, which status mapping 1.1.0 deliberately leaves unmapped, so it could only ever abstain. It now uses `TQWL`. A separate "Unmapped status code" preset keeps the abstention path one click away.

## Alternatives considered

- **Keep abstaining everywhere.** Rejected. It leaves falsified provenance as the only way to see the result page work, which is worse than a labelled route.
- **Fake the numbers in the frontend.** Rejected. It would exercise none of the pipeline and would put invented probabilities in client code, where no gate applies.
- **Reuse `ready` with a warning.** Rejected. Any consumer that checks readiness would treat the demonstration as a model.
- **Commit a prebuilt artifact.** Rejected. A committed file goes stale against the code and looks like a released model. Building takes about 15 seconds.
- **Docker Compose.** Not adopted now. It adds a prerequisite to a stack that needs only Python and Node.

## Consequences

- The full path from a generated dataset to a rendered answer can be run and tested without editing an artifact.
- A screenshot cropped to one percentage could still omit the banner. The badge sits in the same box as each headline figure to reduce that risk, but cannot remove it.
- Scores in the demonstration's reports describe the generator's own rules. They are not evidence about railways and must not be quoted as accuracy.
- The gate is a safeguard against mistakes. As ADR-0011 already records, someone who edits an artifact's provenance by hand is not detected.
- The data blocker is unchanged. A real prediction still needs an approved dataset.

## Validation

Tests are in `backend/tests/demo/`, `frontend/src/components/__tests__/demonstration.test.tsx` and `frontend/e2e/demonstration.spec.ts`; the smoke script starts a demonstration server and checks both targets. Commands and results are in `docs/DEVELOPMENT_LOG.md` under 2026-12-24.
