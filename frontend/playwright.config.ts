import { defineConfig, devices } from '@playwright/test';

/**
 * End-to-end tests: the real backend (offline, synthetic fixtures in e2e/data) serving a build of
 * the page made at start (OP1, as the desktop shortcut runs the app), driven by Chromium. The port
 * differs from the app's (8000/5173) so a running app is not hit. Run: `npm run e2e -- --trace off`.
 */
const PORT = 8010;
/** `scripts/demo-videos` (OP3): the demo walkthroughs recorded, a little slower to watch. */
const RECORDING = !!process.env['DEMO_VIDEO'];

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env['CI'],
  retries: process.env['CI'] ? 1 : 0,
  // The whole test's, not a step's (an expect still fails after its 10 s): a walkthrough takes 4 to
  // 10 s here and passed 30 s on a slow computer. Recorded: slowMo and the captions' pauses.
  timeout: RECORDING ? 600_000 : 120_000,
  expect: { timeout: 10_000 },
  reporter: process.env['CI'] ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `http://127.0.0.1:${String(PORT)}`,
    viewport: { width: 1280, height: 800 },
    trace: 'retain-on-failure',
    ...(RECORDING && {
      video: { mode: 'on', size: { width: 1280, height: 800 } },
      launchOptions: { slowMo: 200 },
    }),
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 } },
    },
  ],
  webServer: {
    command: 'node e2e/serve-backend.mjs',
    url: `http://127.0.0.1:${String(PORT)}/api/health`,
    env: { E2E_BACKEND_PORT: String(PORT) },
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
