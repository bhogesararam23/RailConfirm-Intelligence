# Continuous integration

The active workflow is [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). There is no second mirror of the specification: an earlier copy of this directory held `github-actions-ci.yml`, which was deleted when the workflow landed, and the links below describe the file that runs.

## Jobs

| Job | Runs | Gate |
|---|---|---|
| Backend | `ruff check railconfirm/ tests/`, `mypy` (configured in `backend/pyproject.toml`), `pytest --cov=railconfirm --cov-fail-under=90` | Lint, types, tests and branch coverage must all pass |
| Frontend | `npm ci`, `npm run type-check`, `npm run lint`, `npm test`, `npm run build` | Vitest unit and contract tests, TypeScript, ESLint and a production build |
| Full-stack smoke | Installs backend runtime dependencies, builds the frontend with `NEXT_PUBLIC_API_URL=http://127.0.0.1:8010`, runs `scripts/smoke_full_stack.py` | A real API and a real production build both start on loopback and answer over TCP; the client's own `api.ts` runs against that server; the built bundle names the server that was started. A second server checks the synthetic demonstration (ADR-0053). Server logs upload on failure (ADR-0027) |
| Browser E2E | Installs Playwright's Chromium and runs `npm run test:e2e` | Form, history, operator and demonstration journeys work in a real browser (ADR-0041, ADR-0053). The Playwright report uploads on failure |
| Repository hygiene | `python scripts/check_repository_hygiene.py`, `ruff check --config backend/pyproject.toml scripts/` | Required docs present, relative Markdown links resolve, no secret material or oversized tracked files, no PNR-shaped value in a file that does not declare its data synthetic; the gate scripts themselves are linted |

Triggers: pushes to `main`, pull requests targeting `main`, and manual dispatch. The workflow requests `contents: read` only; it needs no write scope.

Tool versions come from `backend/pyproject.toml`, where the Ruff rule set and the Mypy configuration are declared rather than inherited from a version default. That is deliberate: on 2026-10-22 the same commit passed locally and failed CI because the two environments resolved different Ruff versions and neither configuration selected its rules explicitly.

## Running the same checks locally

```bash
cd backend
ruff check railconfirm/ tests/
mypy
pytest tests/ --cov=railconfirm --cov-fail-under=90

cd ..
python scripts/check_repository_hygiene.py
ruff check --config backend/pyproject.toml scripts/

cd frontend
npm ci
npm run type-check && npm run lint && npm test
NEXT_PUBLIC_API_URL=http://127.0.0.1:8010 npm run build

cd ..
python scripts/smoke_full_stack.py     # starts both processes; see ADR-0027
cd frontend && npm run test:e2e        # real browser; starts its own servers
```

## Known gaps

- The browser job runs Chromium only, against the development server. Screen-reader output and visual regressions are not checked.
- A type error can still appear only in CI. Development tools are pinned to verified versions, but runtime libraries are not (ADR-0010), and mypy reads the type surface of whatever `fastapi`/`starlette` it resolves — so a deprecated API can type-check locally and fail on a newer resolution. That happened on `0bfcd54` with `FastAPI.add_event_handler`; the fix was to use the supported `lifespan` hook rather than suppress it.
- One pytest warning is upstream and not ours: `fastapi.testclient` imports `starlette.testclient` in a way newer starlette deprecates. It is left visible instead of filtered, because a filter would also hide warnings we should be reading.
- The hygiene scan inspects tracked files in the working tree; it is accident prevention, not a credential audit, and a rotated secret still has to be revoked at the provider.
- Coverage is a statement-and-branch floor across the backend package, not a guarantee that any specific behaviour is tested.
