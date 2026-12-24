import { defineConfig, devices } from '@playwright/test';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

function resolvePython(): string {
  if (process.env.PYTHON_BIN) return process.env.PYTHON_BIN;
  const candidates = [
    path.resolve(__dirname, '../.venv/Scripts/python.exe'),
    path.resolve(__dirname, '../.venv/bin/python'),
    path.resolve(__dirname, '../backend/.venv/Scripts/python.exe'),
    path.resolve(__dirname, '../backend/.venv/bin/python'),
  ];
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) return candidate;
  }
  return 'python';
}

const BACKEND_PORT = process.env.BACKEND_PORT || '8010';
const FRONTEND_PORT = process.env.FRONTEND_PORT || '3010';
const DEMO_BACKEND_PORT = process.env.DEMO_BACKEND_PORT || '8012';
const FRONTEND_URL = `http://127.0.0.1:${FRONTEND_PORT}`;
const BACKEND_URL = `http://127.0.0.1:${BACKEND_PORT}`;

// A fresh operator workspace per E2E invocation. The operator workbench refuses a
// repeated seed rather than overwriting an existing batch, so a run must never
// inherit the batches, reviews or exports of a previous run.
const OPERATOR_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'railconfirm-operator-e2e-'));

// Fresh for the same reason: the journal refuses to track one booking twice.
const STORAGE_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'railconfirm-storage-e2e-'));

const BACKEND_DIR = path.resolve(__dirname, '../backend');
const CORS_ORIGINS = JSON.stringify([`http://localhost:${FRONTEND_PORT}`, FRONTEND_URL]);

// The demonstration is reused between runs when the code that produces it is unchanged.
const DEMO_DIR = path.join(os.tmpdir(), 'railconfirm-demo-e2e');

export default defineConfig({
  testDir: './e2e',
  timeout: 30000,
  expect: {
    timeout: 7000,
  },
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: FRONTEND_URL,
    trace: 'on-first-retry',
    // For a machine that already has a Chromium and cannot download Playwright's own.
    launchOptions: process.env.PLAYWRIGHT_CHROMIUM_PATH
      ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH }
      : {},
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: [
    {
      command: `"${resolvePython()}" -m uvicorn railconfirm.api.app:app --host 127.0.0.1 --port ${BACKEND_PORT}`,
      url: `${BACKEND_URL}/v1/health`,
      cwd: BACKEND_DIR,
      reuseExistingServer: !process.env.CI,
      timeout: 30000,
      env: {
        RAILCONFIRM_PERSIST_PREDICTIONS: 'true',
        RAILCONFIRM_OPERATOR_ENABLED: 'true',
        RAILCONFIRM_OPERATOR_DIR: OPERATOR_DIR,
        RAILCONFIRM_STORAGE_DIR: STORAGE_DIR,
        RAILCONFIRM_OUTCOME_JOURNAL: 'true',
        RAILCONFIRM_CONSENT_NOTICE_REVIEWED_BY: 'e2e-test',
        RAILCONFIRM_PSEUDONYM_SALT: 'e2e-only-salt-never-used-with-real-bookings',
        RAILCONFIRM_CORS_ALLOWED_ORIGINS: CORS_ORIGINS,
      },
    },
    {
      // A second backend in demonstration mode (ADR-0053). The page is built against the
      // first one, so e2e/demonstration.spec.ts forwards its API calls here.
      command:
        `"${resolvePython()}" -m railconfirm.demo build --if-stale --out "${DEMO_DIR}" && ` +
        `"${resolvePython()}" -m uvicorn railconfirm.api.app:app --host 127.0.0.1 --port ${DEMO_BACKEND_PORT}`,
      url: `http://127.0.0.1:${DEMO_BACKEND_PORT}/v1/health`,
      cwd: BACKEND_DIR,
      reuseExistingServer: !process.env.CI,
      timeout: 120000,
      env: {
        RAILCONFIRM_DEMO_MODE: 'true',
        RAILCONFIRM_MODELS_DIR: path.join(DEMO_DIR, 'models'),
        RAILCONFIRM_ACTIVE_MODEL_VERSION: 'demo_v1',
        RAILCONFIRM_ACTIVE_MODEL_VERSION_CNF_OR_RAC: 'demo_v1_cnf_or_rac',
        RAILCONFIRM_PERSIST_PREDICTIONS: 'true',
        RAILCONFIRM_OUTCOME_JOURNAL: 'true',
        RAILCONFIRM_STORAGE_DIR: fs.mkdtempSync(path.join(os.tmpdir(), 'railconfirm-demo-store-')),
        RAILCONFIRM_CORS_ALLOWED_ORIGINS: CORS_ORIGINS,
      },
    },
    {
      command: `npx next dev -p ${FRONTEND_PORT}`,
      url: FRONTEND_URL,
      reuseExistingServer: !process.env.CI,
      timeout: 45000,
      env: {
        NEXT_PUBLIC_API_URL: BACKEND_URL,
      },
    },
  ],
});

