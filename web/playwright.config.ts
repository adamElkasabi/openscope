import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { defineConfig, devices } from '@playwright/test';

// One harness, two isolated servers and databases. Never combine their security policies.
const mode = process.env['E2E_MODE'] ?? 'all';
if (!['all', 'public', 'workspace'].includes(mode)) {
  throw new Error('E2E_MODE must be all, public or workspace');
}
const publicPort = Number(process.env['E2E_PORT'] ?? 8765);
const workspacePort = Number(process.env['E2E_WORKSPACE_PORT'] ?? 8766);
const publicDb = `sqlite:///${join(tmpdir(), `openscope-e2e-${process.pid}.db`)}`;
const workspaceDb =
  process.env['E2E_SUPPLIER_DB_URL'] ??
  `sqlite:///${join(tmpdir(), `openscope-workspaces-${process.pid}.db`)}`;
if (publicPort === workspacePort || publicDb === workspaceDb) {
  throw new Error('Public and workspace browser modes require distinct ports and databases');
}
const scanner =
  process.env['E2E_SUPPLIER_SCANNER'] ?? join(tmpdir(), `openscope-test-scanner-${process.pid}.py`);
process.env['E2E_SUPPLIER_DB_URL'] = workspaceDb;
process.env['E2E_SUPPLIER_SCANNER'] = scanner;

function server(port: number, env: Record<string, string>) {
  return {
    command: `cd .. && python -m uvicorn openscope.interfaces.api.app:app --port ${port} --log-level warning`,
    url: `http://localhost:${port}/api/health`,
    reuseExistingServer: false,
    gracefulShutdown: { signal: 'SIGTERM' as const, timeout: 10_000 },
    timeout: 120_000,
    env: { OPENSCOPE_STATIC_DIR: 'web/dist/web/browser', ...env },
  };
}

export default defineConfig({
  globalSetup: './e2e-support/setup.ts',
  fullyParallel: false,
  workers: 1,
  retries: process.env['CI'] ? 1 : 0,
  reporter: process.env['CI'] ? [['list'], ['html', { open: 'never' }]] : 'list',
  expect: { timeout: 10_000 },
  use: { trace: 'off', screenshot: 'only-on-failure' },
  webServer: [
    ...(mode === 'workspace'
      ? []
      : [
          server(publicPort, {
            OPENSCOPE_AUTH_ENABLED: '0',
            OPENSCOPE_PUBLIC_DEMO: '1',
            OPENSCOPE_DB_URL: publicDb,
            OPENSCOPE_DEMO_WRITE_LIMIT: '500',
          }),
        ]),
    ...(mode === 'public'
      ? []
      : [
          server(workspacePort, {
            OPENSCOPE_AUTH_ENABLED: '1',
            OPENSCOPE_PUBLIC_DEMO: '0',
            OPENSCOPE_DB_URL: workspaceDb,
            // Isolated test key; never use this deterministic value outside this harness.
            OPENSCOPE_SECURITY_KEY: Buffer.alloc(32, 7).toString('base64'),
            OPENSCOPE_REGISTRATION_ENABLED: '1',
            OPENSCOPE_REQUIRE_MFA: '0',
            OPENSCOPE_REQUIRE_VERIFIED_EMAIL: '0',
            OPENSCOPE_COOKIE_SECURE: '0',
          }),
        ]),
  ],
  projects: [
    {
      name: 'desktop',
      testDir: './e2e',
      timeout: 60_000,
      testIgnore: /mobile\.spec/,
      use: { ...devices['Desktop Chrome'], baseURL: `http://localhost:${publicPort}` },
    },
    {
      name: 'mobile',
      testDir: './e2e',
      timeout: 60_000,
      testMatch: /mobile\.spec/,
      use: {
        ...devices['iPhone 13'],
        browserName: 'chromium' as const,
        baseURL: `http://localhost:${publicPort}`,
      },
    },
    {
      name: 'workspace-chromium',
      testDir: './e2e-workspaces',
      timeout: 90_000,
      use: { ...devices['Desktop Chrome'], baseURL: `http://localhost:${workspacePort}` },
    },
  ].filter(
    (project) =>
      mode === 'all' || (mode === 'workspace') === (project.name === 'workspace-chromium'),
  ),
});
