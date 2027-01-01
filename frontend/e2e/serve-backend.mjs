// Starts the backend for the Playwright tests: offline, on the synthetic e2e fixtures, with a
// throw-away data directory, serving a build of the page made now (OP1: the app as the shortcut
// runs it, never a stale dist). Cross-platform (Windows + Linux), so it is plain Node, not a shell.
import { spawn, spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const data = resolve(here, 'data');
const backend = resolve(here, '..', '..', 'backend');
const port = process.env.E2E_BACKEND_PORT ?? '8010';
const dataDir = mkdtempSync(join(tmpdir(), 'chartlab-e2e-'));
const uiDir = join(dataDir, 'ui');

// Vite run by node itself: no npx.cmd on Windows, no typecheck (CI's frontend job has it).
const built = spawnSync(
  process.execPath,
  [
    resolve(here, '..', 'node_modules', 'vite', 'bin', 'vite.js'),
    'build',
    '--outDir',
    uiDir,
    '--emptyOutDir',
    '--logLevel',
    'warn',
  ],
  { cwd: resolve(here, '..'), stdio: 'inherit' },
);
if (built.status !== 0) process.exit(built.status ?? 1);

// The order flow of AAPL's last sessions (E10) and its news (E9): offline no provider has them, so
// the run's cache is seeded as the backfill queue would fill it (e2e/data/seed_flow.py and
// seed_news.py). No path is an argument: with the shell (Windows) a space in one would split it.
for (const seed of ['seed_flow', 'seed_news']) {
  const seeded = spawnSync('uv', ['run', 'python', '-m', seed], {
    cwd: backend,
    stdio: 'inherit',
    shell: process.platform === 'win32',
    env: {
      ...process.env,
      PYTHONPATH: [backend, data].join(delimiter),
      CHARTLAB_DATA_DIR: dataDir,
    },
  });
  if (seeded.status !== 0) process.exit(seeded.status ?? 1);
}

const child = spawn(
  'uv',
  ['run', 'python', '-m', 'serve_e2e'], // the tests' port and, after it, the phone's (PH1)
  {
    cwd: backend,
    stdio: 'inherit',
    shell: process.platform === 'win32',
    env: {
      ...process.env,
      PYTHONPATH: [backend, data].join(delimiter),
      E2E_BACKEND_PORT: port,
      OFFLINE: '1',
      FIXTURES_DIR: data,
      UNIVERSE_FILE: join(data, 'universe.toml'),
      RESEARCH_DIR: join(data, 'research'),
      HANDOFF_FILE: join(data, 'handoff.md'), // the demo centre's steps (DC1): not the real list
      CHARTLAB_DATA_DIR: dataDir,
      CHARTLAB_UI_DIR: uiDir,
      TIINGO_API_KEY: '',
      ANTHROPIC_API_KEY: '', // Claude is off in e2e: its answers are stubbed in the browser
      AGENT_THREAD: '0', // the live accounts (AG2) step on Update now only: no board read meanwhile
      BACKUP_THREAD: '0', // backups (M0) only by Back up now, never the developer's BACKUP_DIR
      RELATIONS_THREAD: '0', // the relationships run (QB5) only by Recompute: the screens stay as walked
      RANKING_THREAD: '0', // and the ranking's (QB8), 90 seconds after the start
      GUARD_THREAD: '0', // the portfolio's daily check (RM4) only by Check now: no message meanwhile
      BACKUP_DIR: '',
      BACKUP_PASSWORD: 'made-up-for-the-tests', // DH1: a second folder a test sets is encrypted
    },
  },
);

const stop = () => {
  child.kill();
};
process.on('SIGINT', stop);
process.on('SIGTERM', stop);
child.on('exit', (code) => {
  rmSync(dataDir, { recursive: true, force: true });
  process.exit(code ?? 0);
});
