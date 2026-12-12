import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { defineConfig, devices } from '@playwright/test';

const port = Number(process.env['E2E_PORT'] ?? 8766);
export default defineConfig({
  testDir: './e2e-workspaces',
  workers: 1,
  timeout: 90000,
  expect: { timeout: 10000 },
  use: { baseURL: `http://localhost:${port}`, screenshot: 'only-on-failure' },
  webServer: {
    command: `cd .. && python -m uvicorn openscope.api.app:app --port ${port} --log-level warning`,
    url: `http://localhost:${port}/api/health`,
    timeout: 120000,
    env: {
      OPENSCOPE_AUTH_ENABLED: '1',
      // Isolated test key; never use this deterministic value outside this fixture.
      OPENSCOPE_SECURITY_KEY: Buffer.alloc(32, 7).toString('base64'),
      OPENSCOPE_REGISTRATION_ENABLED: '1',
      OPENSCOPE_REQUIRE_MFA: '0',
      OPENSCOPE_REQUIRE_VERIFIED_EMAIL: '0',
      OPENSCOPE_COOKIE_SECURE: '0',
      OPENSCOPE_PUBLIC_DEMO: '0',
      OPENSCOPE_DB_URL: `sqlite:///${join(tmpdir(), `openscope-workspaces-${process.pid}.db`)}`,
      OPENSCOPE_STATIC_DIR: 'web/dist/web/browser',
    },
  },
  projects: [{ name: 'workspace-chromium', use: { ...devices['Desktop Chrome'] } }],
});
