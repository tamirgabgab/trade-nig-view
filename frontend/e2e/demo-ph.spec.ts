import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearDrawings, clearLedger, expectAccessible, freshStart } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

/**
 * Phase PH's demo: the phone's way in (PH1), its app (PH2), then its chart and markets (PH3). One window plays both: the
 * computer at the tests' address, and the phone, as narrow as one, at the door's own port and name
 * (`e2e/data/serve_e2e.py`). `scripts/demo-videos PH` records it.
 */

test.afterEach(saveDemo);
// The tests share one server: a phone left paired is a Disconnect more on Settings › Phone.
test.afterEach(async ({ page }) => {
  const { phones } = (await (await page.request.get('/api/phone')).json()) as {
    phones: { id: string }[];
  };
  for (const { id } of phones) await page.request.delete(`/api/phone/paired/${id}`);
});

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
  ['alerts', 'Alerts'],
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

/** What the door refuses from now on and a page of the phone needs: nothing. */
function refusals(page: Page, door: string): string[] {
  const refused: string[] = [];
  page.on('response', (r) => {
    const asking = `${r.request().method()} ${new URL(r.url()).pathname}`;
    if (r.url().startsWith(door) && r.status() >= 400 && !NOT_MISSED.includes(asking))
      refused.push(asking);
  });
  return refused;
}

/** Every tick box and list shown and enabled, changed and put back: what is live only reads. */
async function touchAll(page: Page) {
  const fields = page.locator('input[type="checkbox"], select').filter({ visible: true });
  for (let i = 0; i < (await fields.count()); i++) {
    const field = fields.nth(i);
    if (!(await field.isEnabled())) continue;
    if ((await field.getAttribute('type')) === 'checkbox') {
      await field.click();
      await field.click();
      continue;
    }
    const was = await field.inputValue();
    for (const value of await field
      .locator('option')
      .evaluateAll((all) => all.map((o) => (o as HTMLOptionElement).value)))
      if (value !== was) await field.selectOption(value);
    await field.selectOption(was);
  }
  await page.waitForTimeout(300); // the last one's answer
}

test('a phone paired once reads ChartLab and changes nothing (PH1)', async ({ page, baseURL }) => {
  const door = doorOf(baseURL);
  await freshStart(page);
  await clearLedger(page);
  await seedLedger(page);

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
      const refused = refusals(page, door);
      for (const [hash, name] of PAGES) {
        await visit(page, `${door}/#/${hash}`);
        const shown = page.getByRole('region', { name, exact: true });
        await expect(shown.or(page.getByRole('main', { name, exact: true })).first()).toBeVisible();
        await page.waitForLoadState('networkidle');
        await expect(page.getByText('Not on the phone: open ChartLab')).toHaveCount(0);
        expect(refused).toEqual([]);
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

/** From the code on the computer to the app on the phone. */
async function pairPhone(page: Page, door: string) {
  const settings = await phoneSettings(page);
  await settings.getByRole('button', { name: 'Show a code' }).click();
  const code = await settings.getByText(/^\d{4} \d{4}$/).innerText();
  await page.setViewportSize(PHONE);
  await page.goto(door);
  await page.getByLabel('The code’s eight digits').fill(code);
  await page.getByRole('button', { name: 'Pair this phone' }).click();
  await expect(bar(page)).toBeVisible();
}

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
  await pairPhone(page, door);
  const refused = refusals(page, door);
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
        await expect(
          page.getByRole('heading', { name: other, exact: true, level: 2 }),
        ).toBeVisible();
        await page.waitForLoadState('networkidle');
        await expect(edits).toHaveCount(0);
      }
      for (const tab of [...TABS, ...OTHERS]) {
        await visit(page, `${door}/#/portfolio/${tab}`);
        await page.waitForLoadState('networkidle');
        await touchAll(page);
      }
      expect(refused).toEqual([]);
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
      const views = ['status', 'symbol/AAPL', 'day'];
      for (const at of [...OTHERS.map((tab) => `portfolio/${tab}`), ...views]) {
        await visit(page, `${door}/#/${at}`);
        await page.waitForLoadState('networkidle');
        const wide = (await misfits(page)).filter((m) => !m.startsWith('small'));
        expect(wide, at).toEqual([]);
      }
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

const DRAWN = {
  id: 'phone-demo',
  type: 'rectangle',
  points: [
    { time: 1_780_000_000, price: 19 },
    { time: 1_794_000_000, price: 25 },
  ],
  style: { line_color: '#2962FF', line_width: 2, line_style: 'solid' },
  props: {},
  locked: false,
  hidden: false,
  z: 0,
};
const RANG = {
  seq: 2,
  alert_id: 'a1',
  symbol: 'NVDA',
  title: 'NVDA crossing down 800',
  time: 1_795_532_400,
  price: 799.5,
  bar: null,
  earlier: 0,
  due: null,
  late: false,
  kind: 'price',
};

test('the phone’s chart, alerts, calendar and markets for a finger (PH3)', async ({
  page,
  baseURL,
}) => {
  const door = doorOf(baseURL);
  await freshStart(page);
  await clearDrawings(page);
  const saved = (await (await page.request.get('/api/drawings/AAPL')).json()) as {
    revision: number;
  };
  const drew = await page.request.put('/api/drawings/AAPL', {
    data: { revision: saved.revision, drawings: [DRAWN] },
  });
  expect(drew.ok()).toBe(true);
  await pairPhone(page, door);
  const refused = refusals(page, door);
  const legend = page.getByLabel('Price legend');
  const at = page.getByRole('button', { name: /^Symbol search/ });
  const layout = async () => (await page.request.get('/api/layouts')).text();
  const before = await layout();
  // Fingers, as Android sends them.
  const chrome = await page.context().newCDPSession(page);
  await chrome.send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
  const touch = (type: 'touchStart' | 'touchMove' | 'touchEnd', ...points: [number, number][]) =>
    chrome.send('Input.dispatchTouchEvent', {
      type,
      touchPoints: points.map(([x, y], id) => ({ x, y, id })),
    });

  await demoStep(
    page,
    '2521',
    'The phone has a chart of its own: the bars on all its width, one line of legend, six indicators',
    async () => {
      await bar(page).getByRole('button', { name: 'Chart' }).click();
      await expect(legend).toContainText('AAPL · 1D');
      await expect(legend).not.toContainText('Apple Inc.');
      const canvas = await page.getByTestId('chart-canvas').boundingBox();
      expect(canvas?.width).toBe(PHONE.width);
      await page.getByRole('button', { name: 'Indicators' }).click();
      const box = (name: RegExp) => page.getByRole('checkbox', { name });
      for (const name of [/^EMA 20/, /^RSI/]) await box(name).check();
      await box(/^MACD/).check();
      await expect(box(/^RSI/)).not.toBeChecked(); // one under the price at a time
      await page.getByRole('button', { name: 'Close' }).click();
      await expect(legend).toContainText(/EMA 20\s*[\d.]+/);
      await expect(page.getByRole('list', { name: /^MACD.* pane$/ })).toBeVisible();
      await page.reload();
      await expect(legend).toContainText('EMA 20'); // the phone keeps them
      expect(await layout()).toBe(before); // and the computer does not hear of it
    },
  );

  await demoStep(
    page,
    '2522',
    'A watchlist opens over the chart, and a tap on a symbol charts it',
    async () => {
      await page.getByRole('button', { name: 'Watchlists' }).click();
      const sheet = page.getByRole('dialog', { name: 'Watchlist' });
      await expect(sheet.getByRole('button', { name: /^NVDA.*%/ })).toBeVisible();
      await sheet.getByRole('button', { name: /^NVDA/ }).click();
      await expect(sheet).toHaveCount(0);
      await expect(at).toHaveText('NVDA');
      await expect(legend).toContainText('NVDA · 1D');
      await page.getByRole('button', { name: 'Watchlists' }).click();
      await page.goBack(); // Back closes the list, the chart stays
      await expect(sheet).toHaveCount(0);
      await expect(at).toHaveText('NVDA');
    },
  );

  await demoStep(
    page,
    '2523',
    'A long press reads a bar, a finger moves the chart, and a drawing is not moved by it',
    async () => {
      await page.getByRole('button', { name: 'Watchlists' }).click();
      await page.getByRole('dialog').getByRole('button', { name: /^AAPL/ }).click();
      await expect(legend).toContainText('AAPL · 1D');
      await page.waitForLoadState('networkidle');
      await touch('touchStart', [180, 320]);
      await expect(legend).toContainText(/O\s*[\d.]+\s*H\s*[\d.]+\s*L/);
      await touch('touchEnd');
      await expect(page.getByRole('menu')).toHaveCount(0); // the computer's right-click menu
      await touch('touchStart', [180, 400]); // a tap ends it
      await touch('touchEnd');
      await expect(legend).not.toContainText(/O\s*[\d.]+\s*H/);
      const latest = page.getByRole('button', { name: 'Scroll to the latest bar' });
      await expect(latest).toHaveCount(0);
      await touch('touchStart', [60, 320]);
      for (let x = 80; x <= 320; x += 20) await touch('touchMove', [x, 320]);
      await touch('touchEnd');
      await expect(latest).toBeVisible();
      await page.waitForTimeout(1000); // a moved drawing would be saved by now
      const { drawings } = (await (await page.request.get('/api/drawings/AAPL')).json()) as {
        drawings: { points: unknown }[];
      };
      expect(drawings.map((d) => d.points)).toEqual([DRAWN.points]);
      await latest.click();
    },
  );

  await demoStep(
    page,
    '2524',
    'Turned sideways, the chart has the whole screen; turned back, the rows are there again',
    async () => {
      await page.setViewportSize({ width: PHONE.height, height: PHONE.width });
      await expect(bar(page)).toBeHidden();
      const wide = await page.getByTestId('chart-canvas').boundingBox();
      expect(wide?.width).toBe(PHONE.height);
      expect(wide?.height).toBeGreaterThan(PHONE.width - 10);
      await expect(legend).toContainText('AAPL · 1D');
      await page.setViewportSize(PHONE);
      await expect(bar(page)).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2525',
    'Alerts: what rang, the newest first, then the state of each; a tap opens its chart',
    async () => {
      await page.route('**/api/alerts', (route) =>
        route.fulfill({ json: { alerts: [], seq: 2, polled: [], log: [RANG] } }),
      );
      await bar(page).getByRole('button', { name: 'More' }).click();
      await page.getByRole('button', { name: 'Alerts', exact: true }).click();
      await expect(page).toHaveURL(/#\/alerts/);
      const rang = page.getByRole('region', { name: 'What rang' });
      await expect(rang).toContainText('NVDA crossing down 800');
      await expect(page.getByRole('region', { name: 'Your alerts' })).toBeVisible();
      await expect(page.getByRole('button', { name: /^(Create|Delete|Pause)/ })).toHaveCount(0);
      await rang.getByRole('button', { name: /NVDA/ }).click();
      await expect(at).toHaveText('NVDA');
      await page.unroute('**/api/alerts');
    },
  );

  await demoStep(
    page,
    '2526',
    'The calendar opens on what was, the newest first; what is ahead and Month are a tap away',
    async () => {
      await bar(page).getByRole('button', { name: 'More' }).click();
      await page.getByRole('button', { name: 'Calendar', exact: true }).click();
      const days = async (list: string) =>
        (await page.getByRole('list', { name: list }).getByRole('heading').allInnerTexts()).map(
          (day) => day.slice(0, 10).split('/').reverse().join('-'),
        );
      await expect(page.getByRole('list', { name: 'What was' })).toContainText('Christmas');
      const was = await days('What was');
      expect(was).toEqual([...was].sort().reverse());
      await page.getByRole('radio', { name: 'Ahead' }).click();
      const ahead = await days('What is ahead');
      expect(ahead).toEqual([...ahead].sort());
      expect((ahead[0] ?? '') >= (was[0] ?? '')).toBe(true);
      await expect(page.getByRole('checkbox', { name: 'Dividends' })).toBeHidden();
      await page.getByText('Filters', { exact: true }).click();
      await expect(page.getByRole('checkbox', { name: 'Dividends' })).toBeVisible();
      await page.getByRole('radio', { name: 'Month' }).click();
      const month = page.getByRole('table', { name: /events$/ });
      expect(await month.evaluate((t) => t.scrollWidth - t.clientWidth)).toBeLessThanOrEqual(1);
    },
  );

  await demoStep(
    page,
    '2527',
    'Markets: the movers, then the sectors as a list; a sector opens its stocks, a stock its chart',
    async () => {
      await bar(page).getByRole('button', { name: 'Markets' }).click();
      const markets = page.getByRole('region', { name: 'Markets', exact: true });
      await expect(markets.getByRole('heading', { level: 2 })).toHaveText([
        'Movers',
        'Sectors',
        'News',
        'Breadth',
        /Israel|Macro/,
        /Israel|Macro/,
      ]);
      const tech = markets.locator('details').filter({ hasText: 'Information Technology' });
      await tech.locator('summary').click();
      await tech.getByRole('button', { name: /^MSFT/ }).click();
      await expect(at).toHaveText('MSFT');
    },
  );

  await demoStep(
    page,
    '2528',
    'These four fit 360, 390 and 412 too: nothing wider than the screen, every button for a finger',
    async () => {
      for (const view of ['chart', 'alerts', 'calendar', 'markets']) {
        await visit(page, `${door}/#/${view}`);
        await page.waitForLoadState('networkidle');
        for (const width of [360, 390, 412]) {
          await page.setViewportSize({ width, height: 800 });
          await page.waitForTimeout(200);
          expect(await misfits(page), `${view} at ${String(width)}`).toEqual([]);
        }
        await expectAccessible(page, `${view} on the phone`);
      }
      expect(refused).toEqual([]);
    },
  );
  await page.setViewportSize(COMPUTER);
  await page.goto('/#/today');
  await clearDrawings(page);
});

test('the phone’s history, and its last look without the computer (PH4)', async ({
  page,
  baseURL,
}) => {
  const door = doorOf(baseURL);
  await freshStart(page);
  await clearLedger(page);
  await seedLedger(page);
  await pairPhone(page, door);
  const refused = refusals(page, door);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const away = page.getByRole('status').filter({ hasText: 'No answer from the computer.' });
  const portfolio = page.getByRole('region', { name: 'Portfolio', exact: true });
  const trades = page.getByRole('region', { name: 'Transactions' });
  /** What the phone holds: the answers by their names, and whether the app's page is there. */
  const held = (at = page) =>
    at.evaluate(async () => {
      const names = (await indexedDB.databases()).map((d) => d.name);
      if (!names.includes('chartlab-kept')) return { answers: [] as string[], page: false };
      const db = await new Promise<IDBDatabase>((resolve) => {
        const request = indexedDB.open('chartlab-kept');
        request.onsuccess = () => {
          resolve(request.result);
        };
      });
      const answers = await new Promise<string[]>((resolve) => {
        const request = db.transaction('answers').objectStore('answers').getAllKeys();
        request.onsuccess = () => {
          resolve(request.result.map(String));
        };
      });
      db.close();
      return { answers, page: (await caches.match('/')) !== undefined };
    });
  const offline = (off: boolean) => page.context().setOffline(off);

  await demoStep(
    page,
    '2533',
    'The portfolio has every transaction, the newest first, a year at a time; a tap opens its day',
    async () => {
      await bar(page).getByRole('button', { name: 'Portfolio' }).click();
      await eye(page).click();
      await expect(trades.locator('summary').first()).toHaveText(/^2026 · \d+ transactions$/);
      const newest = trades.getByRole('button').first();
      await expect(newest).toContainText('Sell AAPL');
      await expect(newest).toContainText('07/01/2026 · 12 × $130.00 · commission $3.00');
      await newest.click();
      await expect(page).toHaveURL(/#\/day\/2026-01-07/);
      await expect(page.getByRole('region', { name: 'Day', exact: true })).toContainText('AAPL');
    },
  );

  await demoStep(
    page,
    '2534',
    'Today says what was before what is ahead, and the chart goes to a day of the past',
    async () => {
      await bar(page).getByRole('button', { name: 'Chart' }).click();
      await expect(page.getByLabel('Price legend')).toContainText('AAPL · 1D');
      const latest = page.getByRole('button', { name: 'Scroll to the latest bar' });
      await expect(latest).toHaveCount(0);
      await page.getByRole('button', { name: 'Go to date' }).click();
      const days = page.getByRole('dialog', { name: 'Go to date' });
      await days.getByRole('combobox', { name: 'Year' }).selectOption('2024');
      await days.locator('[data-day^="2024"]:enabled').first().click();
      await expect(latest).toBeVisible();
      await bar(page).getByRole('button', { name: 'Today' }).click();
      const cards = await page
        .getByRole('region', { name: 'Today', exact: true })
        .getByRole('heading')
        .allInnerTexts();
      const place = (name: string) => cards.findIndex((c) => c.startsWith(name));
      expect(place('Portfolio')).toBeGreaterThanOrEqual(0);
      expect(place('Coming up')).toBeGreaterThan(place('Movers'));
    },
  );

  let there = '';
  await demoStep(
    page,
    '2535',
    'With the computer off the app still opens, with the time its numbers are of and nothing else new',
    async () => {
      await visit(page, `${door}/#/portfolio/holdings`);
      await eye(page).click();
      there = await headline(page).innerText();
      // All of it was read ahead: the history's tabs, then the charts of what is held.
      const read = () => page.evaluate(() => localStorage.getItem('chartlab.phoneRead'));
      await expect.poll(read, { timeout: 40_000 }).not.toBeNull();
      expect((await held()).answers.join()).toContain('["bars","TEVA.TA","1D"');
      // An update of the computer's ChartLab is the phone's too, over an older page it kept.
      const kept = () => page.evaluate(async () => (await caches.match('/'))?.text());
      const build = await kept();
      expect(build).toContain('/assets/');
      await page.evaluate(async () => {
        await (await caches.open('chartlab-shell')).put('/', new Response('an older build'));
        localStorage.removeItem('chartlab.phoneRead');
      });
      await visit(page, `${door}/#/portfolio/holdings`);
      await expect.poll(read, { timeout: 40_000 }).not.toBeNull();
      expect(await kept()).toBe(build);
      await offline(true);
      await visit(page, `${door}/#/portfolio/holdings`);
      await expect(away).toHaveText(
        /^No answer from the computer\. As of \d{2}\/\d{2}\/\d{4} \d{2}:\d{2}\.\s*$/,
      );
      await expect(portfolio).toContainText('••••'); // hidden at this opening too
      await eye(page).click();
      await expect(headline(page)).toHaveText(there);
      await expect(trades.getByRole('button').first()).toContainText('Sell AAPL');
      await expectAccessible(page, 'the app without the computer');
      expect(await misfits(page)).toEqual([]);
    },
  );

  await demoStep(
    page,
    '2536',
    'The next day too, the whole history is there without having been opened, and a holding’s chart',
    async () => {
      const next = await page.context().newPage();
      next.on('pageerror', (e) => errors.push(e.message));
      await next.setViewportSize(PHONE);
      await next.clock.install({ time: Date.now() + 86_400_000 }); // for every window from here on
      const line = next.getByRole('status').filter({ hasText: 'No answer from the computer.' });
      const whole = /As of \d{2}\/\d{2}\/\d{4} \d{2}:\d{2}\.\s*$/; // and nothing was not kept
      await next.goto(`${door}/#/chart`);
      await expect(next.getByLabel('Price legend')).toContainText(/AAPL · 1D.*C\s*[\d.]+/s);
      await expect(line).toHaveText(whole);
      await bar(next).getByRole('button', { name: 'Portfolio' }).click();
      // Tapped from tab to tab, as a hand does: what was kept a day ago is asked of nobody.
      const tabs = ['Performance', 'Net worth', 'Income', 'Holdings'];
      const others = ['Decisions', 'Allocation', 'Risk', 'Stress', 'Goals'];
      for (const tab of [...tabs, ...others]) {
        if (others.includes(tab)) {
          await next.getByRole('button', { name: 'More of the portfolio' }).click();
          await next.getByRole('button', { name: tab, exact: true }).click();
        } else await next.getByRole('tab', { name: tab }).click();
        await expect(next.getByText(/^(Reading|Could not load)/), tab).toHaveCount(0);
        await expect(line, tab).toHaveText(whole);
        await expect(next.getByText('does not answer'), tab).toHaveCount(0);
      }
      await bar(next).getByRole('button', { name: 'Chart' }).click();
      await next.getByRole('button', { name: /^Symbol search/ }).click();
      await next.keyboard.type('TEVA');
      await next.getByRole('option', { name: /TEVA/ }).first().click();
      await expect(next.getByLabel('Price legend')).toContainText(/TEVA\.TA · 1D.*C\s*[\d.]+/s);
      await expect(line).toHaveText(whole);
      await next.setViewportSize({ width: PHONE.height, height: PHONE.width });
      await expect(bar(next)).toBeHidden();
      await expect(line).toBeVisible(); // an old price keeps its time on the whole screen too
      await next.setViewportSize(PHONE);
      await bar(next).getByRole('button', { name: 'Markets' }).click(); // never opened there
      await expect(line).toContainText('What is missing here was not kept.');
      await next.close();
    },
  );

  await demoStep(
    page,
    '2537',
    'When the computer answers again, the line goes and the page fills in by itself',
    async () => {
      await bar(page).getByRole('button', { name: 'Markets' }).click();
      await expect(away).toContainText('What is missing here was not kept.');
      await offline(false);
      await expect(away).toHaveCount(0, { timeout: 15_000 });
      await expect(page.getByRole('heading', { name: 'Movers', level: 2 })).toBeVisible();
      expect(refused).toEqual([]);
      expect(errors).toEqual([]);
    },
  );

  await demoStep(
    page,
    '2538',
    'After seven days without the computer nothing is shown, and nothing is left on the phone',
    async () => {
      await page.goto('about:blank');
      await offline(true);
      const later = await page.context().newPage();
      await later.clock.setSystemTime(Date.now() + 9 * 86_400_000);
      await later.goto(`${door}/#/portfolio/holdings`);
      await expect(later.getByRole('status').first()).toHaveText(
        'No answer from the computer. What is missing here was not kept.',
      );
      await expect(later.getByText(/₪|••••/)).toHaveCount(0);
      expect((await held(later)).answers).toEqual([]);
      await later.close();
      await offline(false);
    },
  );

  await demoStep(
    page,
    '2539',
    'More has the switch: turned off, what was kept is deleted at once and nothing more is',
    async () => {
      await visit(page, `${door}/#/today`);
      await expect.poll(async () => (await held()).answers.length).toBeGreaterThan(3);
      await bar(page).getByRole('button', { name: 'More' }).click();
      await page.getByRole('checkbox', { name: /^Keep what I read/ }).click();
      await expect.poll(async () => (await held()).answers).toEqual([]);
      await page.getByRole('button', { name: 'Close', exact: true }).click();
      await visit(page, `${door}/#/portfolio/holdings`);
      await expect(portfolio).toContainText('••••');
      expect((await held()).answers).toEqual([]);
      await bar(page).getByRole('button', { name: 'More' }).click();
      await page.getByRole('checkbox', { name: /^Keep what I read/ }).click();
      await expect.poll(async () => (await held()).answers.length).toBeGreaterThan(3);
    },
  );

  await demoStep(
    page,
    '2540',
    'Disconnected on the computer, the phone asks for a code and holds nothing of what it read',
    async () => {
      const { phones } = (await (await page.request.get('/api/phone')).json()) as {
        phones: { id: string }[];
      };
      for (const { id } of phones) await page.request.delete(`/api/phone/paired/${id}`);
      await expect(page.getByRole('heading', { name: 'Pair this phone' })).toBeVisible({
        timeout: 20_000,
      });
      await expect
        .poll(() =>
          page.evaluate(async () => ({
            answers: (await indexedDB.databases()).length,
            files: (await caches.keys()).length,
            settings: localStorage.length,
            workers: (await navigator.serviceWorker.getRegistrations()).length,
          })),
        )
        .toEqual({ answers: 0, files: 0, settings: 0, workers: 0 });
      // The word that nothing is to be kept is the user's, and stays for the next pairing.
      await page.evaluate(() => {
        localStorage.setItem('chartlab.phoneKeeping', '{"state":{"on":false},"version":0}');
        localStorage.setItem('chartlab.phoneRead', 'x');
      });
      await page.reload();
      await expect
        .poll(() => page.evaluate(() => Object.keys(localStorage)))
        .toEqual(['chartlab.phoneKeeping']);
      await page.evaluate(() => {
        localStorage.clear();
      });
    },
  );
  await page.setViewportSize(COMPUTER);
  await page.goto('/#/today');
  await clearLedger(page);
});

/** The four tabs made for the phone. */
const TABS = ['holdings', 'performance', 'net-worth', 'income-tax'];
const OTHERS = ['decisions', 'allocation', 'risk', 'stress', 'goals'];

/** Refused on the phone and not missed there: the strategies' board, the backfill's line and the
 *  imported files' list are the computer's. */
const NOT_MISSED = [
  'GET /api/leaderboard/position',
  'GET /api/backfill',
  'GET /api/ledger/imports',
];
