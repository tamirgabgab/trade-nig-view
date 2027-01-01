import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, freshStart } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

/**
 * Phase PH's demo: the phone's way in (PH1). One window plays both: the computer at the tests'
 * address, and the phone, as narrow as one, at the door's own port and name
 * (`e2e/data/serve_e2e.py`). `scripts/demo-videos PH` records it.
 */

test.afterEach(saveDemo);

const COMPUTER = { width: 1280, height: 800 };
const PHONE = { width: 390, height: 844 };

/** The pages a phone may read, and the heading or region each opens with. */
const PAGES = [
  ['today', 'Today'],
  ['portfolio/holdings', 'Portfolio'],
  ['portfolio/income-tax', 'Portfolio'],
  ['portfolio/net-worth', 'Portfolio'],
  ['chart', 'Chart'],
  ['markets', 'Markets'],
  ['calendar', 'Calendar'],
  ['day', 'Day'],
  ['symbol/AAPL', 'Symbol'],
  ['status', 'Status'],
] as const;

/** What the server answers a request of the page shown, whatever its screen offers. */
const asked = (page: Page, method: string, path: string) =>
  page.evaluate(async ([m, p]) => (await fetch(p, { method: m })).status, [method, path] as const);

/** Settings › Phone on the computer. */
async function phoneSettings(page: Page) {
  await page.setViewportSize(COMPUTER);
  await page.goto('/#/today');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Phone' }).click();
  return settings;
}

test('a phone paired once reads ChartLab and changes nothing (PH1)', async ({ page, baseURL }) => {
  const door = (baseURL ?? '')
    .replace('127.0.0.1', 'phone.localhost')
    .replace(/\d+$/, (port) => String(Number(port) + 1));
  await freshStart(page);
  await clearLedger(page);
  await seedLedger(page);
  const headline = (at: Page) =>
    at
      .getByRole('region', { name: 'Portfolio', exact: true })
      .getByText(/^₪[\d,.]+$/)
      .first();
  /** What the phone asked for and was refused. */
  let refused: string[] = [];
  page.on('response', (r) => {
    if (r.url().startsWith(door) && r.status() >= 400)
      refused.push(`${r.request().method()} ${new URL(r.url()).pathname}`);
  });

  let code = '';
  await demoStep(
    page,
    '2500',
    'On the computer: Settings › Phone shows a code for five minutes, and the address as a square to scan',
    async () => {
      const settings = await phoneSettings(page);
      await expect(settings.getByText('No phone is paired.')).toBeVisible();
      await settings.getByRole('button', { name: 'Show a code' }).click();
      await expect(settings.getByRole('img', { name: 'The address as a QR code' })).toBeVisible();
      code = await settings.getByText(/^\d{4} \d{4}$/).innerText();
    },
  );

  const digits = page.getByLabel('The code’s eight digits');
  const submit = page.getByRole('button', { name: 'Pair this phone' });
  await demoStep(
    page,
    '2501',
    'On the phone: nothing but the page that asks for the code, and a wrong one opens nothing',
    async () => {
      await page.setViewportSize(PHONE);
      await page.goto(`${door}/#/portfolio`);
      await expect(page.getByRole('heading', { name: 'Pair this phone' })).toBeVisible();
      await digits.fill(code === '1111 1111' ? '2222 2222' : '1111 1111');
      await submit.click();
      await expect(page.getByRole('alert')).toContainText('That code does not open ChartLab');
      expect(await asked(page, 'GET', '/api/ledger/holdings')).toBe(401);
    },
  );

  await demoStep(
    page,
    '2502',
    'The right code opens ChartLab, with the same value as on the computer',
    async () => {
      await digits.fill(code);
      await submit.click();
      await expect(page.getByRole('button', { name: 'Planner', exact: true })).toBeVisible();
      await page.goto(`${door}/#/portfolio/holdings`);
      await expect(headline(page)).toBeVisible();
      const there = await headline(page).innerText();
      await page.setViewportSize(COMPUTER);
      await page.goto('/#/portfolio/holdings');
      await expect(headline(page)).toHaveText(there);
      const said = (await (await page.request.get('/api/inbox')).json()) as {
        messages: { title: string }[];
      };
      expect(said.messages[0]?.title).toContain('was paired with ChartLab');
    },
  );

  await demoStep(
    page,
    '2503',
    'Every page that is for the phone opens on it, as on the computer',
    async () => {
      await page.setViewportSize(PHONE);
      for (const [hash, name] of PAGES) {
        refused = [];
        await page.goto(`${door}/#/${hash}`);
        const shown = page.getByRole('region', { name, exact: true });
        await expect(shown.or(page.getByRole('main', { name, exact: true })).first()).toBeVisible();
        await page.waitForLoadState('networkidle');
        await expect(page.getByText('Not on the phone: open ChartLab')).toHaveCount(0);
        expect(refused.filter((r) => !NOT_MISSED.includes(r))).toEqual([]);
      }
    },
  );

  await demoStep(
    page,
    '2504',
    'The phone changes nothing: a theme picked there stays there, and a transaction is refused',
    async () => {
      const before: unknown = await (await page.request.get('/api/settings')).json();
      await page.getByRole('button', { name: /theme/i }).first().click();
      await page.goto(`${door}/#/planner`);
      await expect(page.getByText(/Planner is not on the phone/)).toBeVisible();
      expect(await asked(page, 'POST', '/api/ledger/transactions')).toBe(403);
      expect(await (await page.request.get('/api/settings')).json()).toEqual(before);
    },
  );

  await demoStep(
    page,
    '2505',
    'Disconnect on the computer: the phone asks for a code again at its next step',
    async () => {
      const settings = await phoneSettings(page);
      await settings.getByRole('button', { name: /^Disconnect/ }).click();
      await expect(settings.getByText('No phone is paired.')).toBeVisible();
      await page.setViewportSize(PHONE);
      await page.goto(`${door}/#/today`);
      await expect(page.getByRole('heading', { name: 'Pair this phone' })).toBeVisible();
    },
  );
  await clearLedger(page);
});

/** Refused on the phone and not missed there: the strategies' board, the backfill's line, the
 *  backups' warning and the imported files' list are the computer's. */
const NOT_MISSED = [
  'GET /api/leaderboard/position',
  'GET /api/backfill',
  'GET /api/backups',
  'GET /api/ledger/imports',
  'GET /api/layouts/Unnamed', // none was saved yet
];
