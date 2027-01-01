import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, expectAccessible, freshStart } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

/**
 * Phase PH's demo: the phone's way in (PH1), then its app (PH2). One window plays both: the
 * computer at the tests' address, and the phone, as narrow as one, at the door's own port and name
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

/** The door's address: the phone's port and name. */
const doorOf = (baseURL: string | undefined) =>
  (baseURL ?? '')
    .replace('127.0.0.1', 'phone.localhost')
    .replace(/\d+$/, (port) => String(Number(port) + 1));
const headline = (at: Page) =>
  at
    .getByRole('region', { name: 'Portfolio', exact: true })
    .getByText(/^₪[\d,.]+$/)
    .first();
const bar = (at: Page) => at.getByRole('navigation', { name: 'Views' });
const eye = (at: Page) => at.getByRole('button', { name: 'Hide amounts' });
/** The phone opens an address as a new visit: with the same page but the `#` it would not load. */
async function visit(page: Page, url: string) {
  await page.goto('about:blank');
  await page.goto(url);
}

test('a phone paired once reads ChartLab and changes nothing (PH1)', async ({ page, baseURL }) => {
  const door = doorOf(baseURL);
  await freshStart(page);
  await clearLedger(page);
  await seedLedger(page);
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
      await bar(page).getByRole('button', { name: 'Portfolio' }).click();
      await eye(page).click();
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
    'Every page that is for the phone opens on it, and asks for nothing that is refused',
    async () => {
      await page.setViewportSize(PHONE);
      for (const [hash, name] of PAGES) {
        refused = [];
        await visit(page, `${door}/#/${hash}`);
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
    'The phone changes nothing: amounts shown there change no setting, and a transaction is refused',
    async () => {
      const before: unknown = await (await page.request.get('/api/settings')).json();
      await eye(page).click();
      await expect(eye(page)).toHaveAttribute('aria-pressed', 'false');
      await visit(page, `${door}/#/planner`);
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

/** What is wider than the screen with nothing to scroll it, and every target under 48px that is
 *  not a word in a sentence. */
const misfits = (page: Page) =>
  page.evaluate(() => {
    const found: string[] = [];
    const name = (e: Element) =>
      `${e.tagName} ${(e.getAttribute('aria-label') ?? e.textContent).trim().slice(0, 40)}`;
    const scrolled = (e: Element) => {
      for (let a = e.parentElement; a !== null; a = a.parentElement)
        if (getComputedStyle(a).overflowX !== 'visible')
          return a.getBoundingClientRect().right <= innerWidth + 0.5;
      return false;
    };
    for (const e of document.querySelectorAll('body *')) {
      const box = e.getBoundingClientRect();
      if (box.width === 0 || !e.checkVisibility({ visibilityProperty: true })) continue;
      if (e.closest('[inert], svg, [class*="skip" i]') !== null) continue;
      if (box.right > innerWidth + 0.5 && !scrolled(e)) found.push(`wide: ${name(e)}`);
      const target = e.matches('button, select, summary, input:not([type="checkbox"])');
      if (target && box.height < 47.5 && e.closest('p') === null) found.push(`small: ${name(e)}`);
    }
    // A cell that stays in place while its table scrolls is still beside its own row's numbers.
    for (const cell of document.querySelectorAll('section :is(th, td)')) {
      const row = cell.closest('tr');
      if (row === null || !cell.checkVisibility({ visibilityProperty: true })) continue;
      const off = cell.getBoundingClientRect().top - row.getBoundingClientRect().top;
      if (Math.abs(off) > 1.5) found.push(`off its row: ${name(cell)}`);
    }
    if (document.documentElement.scrollWidth > innerWidth) found.push('the page is wider');
    return [...new Set(found)];
  });

test('the phone’s app: Today and the portfolio for a finger (PH2)', async ({ page, baseURL }) => {
  const door = doorOf(baseURL);
  await freshStart(page);
  await clearLedger(page);
  await seedLedger(page);
  const settings = await phoneSettings(page);
  await settings.getByRole('button', { name: 'Show a code' }).click();
  const code = await settings.getByText(/^\d{4} \d{4}$/).innerText();
  await page.setViewportSize(PHONE);
  await page.goto(door);
  await page.getByLabel('The code’s eight digits').fill(code);
  await page.getByRole('button', { name: 'Pair this phone' }).click();
  await expect(bar(page)).toBeVisible();
  const more = bar(page).getByRole('button', { name: 'More' });
  const portfolio = page.getByRole('region', { name: 'Portfolio', exact: true });
  const shown = () => page.getByText(/^₪[\d,.]+$/).filter({ visible: true });

  await demoStep(
    page,
    '2512',
    'Chrome can install it: a name, an icon and a window of its own, that opens on Today',
    async () => {
      const chrome = await page.context().newCDPSession(page);
      const { installabilityErrors } = await chrome.send('Page.getInstallabilityErrors');
      // The tests' window is a private one, which installs nothing.
      const problems = installabilityErrors.map((e) => e.errorId);
      expect(problems.filter((id) => id !== 'in-incognito')).toEqual([]);
      const { data } = await chrome.send('Page.getAppManifest');
      expect(JSON.parse(data ?? '{}')).toMatchObject({
        name: 'ChartLab',
        display: 'standalone',
        start_url: '/#/today',
      });
      await expect(page).toHaveURL(`${door}/#/today`);
      await expect(page.getByRole('heading', { name: 'Today', exact: true })).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2513',
    'The amounts are hidden at every opening; a tap on the eye shows them until the app is left',
    async () => {
      const now = page.getByRole('region', { name: 'Today', exact: true });
      await expect(now).toContainText('••••');
      await expect(now).toContainText(/%/); // a percent says no amount
      await expect(shown()).toHaveCount(0);
      await eye(page).click();
      await expect(shown().first()).toBeVisible();
      await page.reload();
      await expect(now).toContainText('••••');
      await expect(shown()).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '2514',
    'The bar goes between the views, More has the others, and Back goes back',
    async () => {
      for (const view of ['Portfolio', 'Chart', 'Markets']) {
        const to = bar(page).getByRole('button', { name: view });
        await to.click();
        await expect(to).toHaveAttribute('aria-current', 'page');
      }
      await expect(page.getByRole('heading', { name: 'Markets', exact: true })).toBeVisible();
      await more.click();
      await page.getByRole('button', { name: 'Calendar', exact: true }).click();
      await expect(page).toHaveURL(/#\/calendar/);
      await page.goBack();
      await expect(page).toHaveURL(/#\/markets/);
      await page.goBack();
      await expect(page.getByRole('button', { name: /^Symbol search/ })).toBeVisible();
    },
  );

  const holdings = page.getByRole('list', { name: 'Holdings' });
  const rows = holdings.getByRole('listitem');
  await demoStep(
    page,
    '2515',
    'A holding in two lines, by its last session or since it was bought; a tap opens the rest',
    async () => {
      await bar(page).getByRole('button', { name: 'Portfolio' }).click();
      await eye(page).click();
      const first = rows.first();
      const session = await first.innerText();
      await page.getByRole('radio', { name: 'Since bought' }).click();
      await expect(first).not.toHaveText(session);
      await first.locator('summary').click();
      for (const line of ['Units', 'Price', 'Average cost', 'Cost', 'Weight'])
        await expect(first.getByText(line, { exact: true })).toBeVisible();
      await first.locator('summary').click();
      // The same numbers as the computer's table.
      const value = (text: string) => text.match(/₪[\d,.]+/)?.[0] ?? '';
      const here = (await rows.locator('summary > strong').allInnerTexts()).map(value).sort();
      expect(here.length).toBeGreaterThan(1);
      await page.setViewportSize(COMPUTER);
      await page.goto('/#/portfolio/holdings');
      const table = page.getByRole('table', { name: 'Holdings' });
      await expect(table).toBeVisible();
      const text = await table.innerText();
      for (const one of here) expect(text).toContain(one);
      await page.setViewportSize(PHONE);
    },
  );

  await demoStep(
    page,
    '2516',
    'Four tabs, and the other five in a list; nothing there adds, changes or deletes',
    async () => {
      await visit(page, `${door}/#/portfolio/net-worth`);
      await expect(page.getByRole('tab')).toHaveText([
        'Holdings',
        'Performance',
        'Net worth',
        'Income',
      ]);
      const edits = page
        .getByRole('button', { name: /^(Add|Edit|Delete|Save|Confirm|Change|Import|Mark)\b/ })
        .filter({ visible: true });
      for (const tab of ['Net worth', 'Income']) {
        await page.getByRole('tab', { name: tab }).click();
        await page.waitForLoadState('networkidle');
        await expect(portfolio.getByRole('heading', { level: 2 }).first()).toBeVisible();
        await expect(edits).toHaveCount(0);
      }
      for (const other of ['Decisions', 'Allocation', 'Risk', 'Stress', 'Goals']) {
        await page.getByRole('button', { name: 'More of the portfolio' }).click();
        await page.getByRole('button', { name: other, exact: true }).click();
        await expect(page.getByRole('heading', { name: other, level: 2 })).toBeVisible();
        await page.waitForLoadState('networkidle');
        await expect(edits).toHaveCount(0);
      }
    },
  );

  await demoStep(
    page,
    '2517',
    'On a screen of 360, 390 and 412 nothing is wider than it, and every button fits a finger',
    async () => {
      for (const at of ['today', ...TABS.map((tab) => `portfolio/${tab}`)]) {
        await visit(page, `${door}/#/${at}`);
        await page.waitForLoadState('networkidle');
        for (const width of [360, 390, 412]) {
          await page.setViewportSize({ width, height: 800 });
          await page.waitForTimeout(200);
          expect(await misfits(page), `${at} at ${String(width)}`).toEqual([]);
        }
        await expectAccessible(page, `${at} on the phone`);
      }
      // The others are as on the computer, but one wider than the screen would shrink the whole app.
      await page.setViewportSize({ width: 360, height: 800 });
      const others = ['decisions', 'allocation', 'risk', 'stress', 'goals'];
      const views = ['chart', 'markets', 'calendar', 'status', 'symbol/AAPL', 'day'];
      for (const at of [...others.map((tab) => `portfolio/${tab}`), ...views]) {
        await visit(page, `${door}/#/${at}`);
        await page.waitForLoadState('networkidle');
        const wide = (await misfits(page)).filter((m) => !m.startsWith('small'));
        expect(wide, at).toEqual([]);
      }
      // A rule for a finger's sizes must not break what has sizes of its own.
      await visit(page, `${door}/#/markets`);
      const tiles = page.getByRole('group', { name: /^The sectors' members/ }).getByRole('button');
      await expect(tiles.first()).toBeVisible();
      const grown = await tiles.evaluateAll(
        (all) =>
          all.filter((t) => {
            const own = parseFloat((t as HTMLElement).style.height);
            return own > 0 && t.getBoundingClientRect().height > own + 1;
          }).length,
      );
      expect(grown).toBe(0);
      await visit(page, `${door}/#/calendar`);
      const month = page.getByRole('table', { name: /events$/ });
      await expect(month).toBeVisible();
      expect(await month.evaluate((t) => t.scrollWidth - t.clientWidth)).toBeLessThanOrEqual(1);
      await visit(page, `${door}/#/chart`);
      await page.getByRole('button', { name: 'Go to date' }).click();
      await expect(page.getByRole('dialog', { name: 'Go to date' })).toBeInViewport({ ratio: 1 });
      await page.keyboard.press('Escape');
      // A link inside Income goes to its section, as on the computer.
      await visit(page, `${door}/#/portfolio/income-tax`);
      await page.getByRole('button', { name: 'See the year-end list' }).click();
      await expect(
        page.getByRole('heading', { name: 'Losses that would lower this year', exact: false }),
      ).toBeInViewport();
      await more.click();
      expect(await misfits(page), 'More').toEqual([]);
    },
  );
  await clearLedger(page);
});

/** The four tabs made for the phone. */
const TABS = ['holdings', 'performance', 'net-worth', 'income-tax'];

/** Refused on the phone and not missed there: the strategies' board, the backfill's line, the
 *  backups' warning and the imported files' list are the computer's. */
const NOT_MISSED = [
  'GET /api/leaderboard/position',
  'GET /api/backfill',
  'GET /api/backups',
  'GET /api/ledger/imports',
  'GET /api/layouts/Unnamed', // none was saved yet
];
