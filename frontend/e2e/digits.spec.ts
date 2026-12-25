/**
 * The 2-digit rule (UX4, ADR 0105, the user's standing rule of 2026-12-05): no number on the main
 * screens shows more than 2 decimals. The exceptions the user decided carry `data-digits` (a
 * statistic, the ₪/$ rate, a price by a symbol's finer tick, a crypto quantity); input fields show
 * what was typed and are not read.
 */
import { expect, test, type Page } from '@playwright/test';

import { drawnDesk, eachStep } from './deskScan.ts';
import { clearDrawings, freshStart, openDetails, openTab, reload } from './fixtures.ts';
import { TRADE } from './followUpTrade.ts';
import { WATCHER } from './guideWalk.ts';

test.use({ viewport: { width: 1440, height: 900 } });

/** Every visible text with a number of 3 or more decimals, outside `[data-digits]`. */
async function overlong(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const found: string[] = [];
    const pattern = /(?<![\d.])\d[\d,]*\.\d{3,}(?![\d.])/;
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
      const text = node.textContent ?? '';
      const parent = node.parentElement;
      if (parent === null || !pattern.test(text)) continue;
      if (parent.closest('[data-digits], script, style, svg title') !== null) continue;
      if (!parent.checkVisibility()) continue;
      found.push(text.trim().slice(0, 120));
    }
    return found;
  });
}

async function view(page: Page, name: RegExp) {
  await page.getByRole('navigation', { name: 'Views' }).getByRole('button', { name }).click();
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test('the chart, its legends and its side panels show at most 2 decimals', async ({ page }) => {
  test.setTimeout(120_000);
  await expect.poll(() => overlong(page)).toEqual([]);
  await openTab(page, 'Statistics');
  // The seasonality's p values come a moment later: counted once they are there.
  await expect(page.getByRole('table', { name: 'Turn of month' })).toBeVisible();
  await expect.poll(() => overlong(page), { message: 'Statistics' }).toEqual([]);
  // The verdict cards and their Details (UX13): a statistic's 3 decimals are marked, the rest not.
  for (const name of ['Regime', 'Forecast', 'Risk', 'Volatility']) {
    await openTab(page, name);
    await expect(page.getByRole('region', { name: 'Headline' })).toBeVisible({ timeout: 30_000 });
    await expect.poll(() => overlong(page), { message: name }).toEqual([]);
    await openDetails(page);
    await expect.poll(() => overlong(page), { message: `${name}: Details` }).toEqual([]);
  }
});

test('the Desk with a drawn plan shows at most 2 decimals in every step (DT14)', async ({
  page,
}) => {
  test.setTimeout(180_000);
  const steps = await drawnDesk(page);
  await eachStep(steps, async (title) => {
    await page.waitForTimeout(500);
    await expect.poll(() => overlong(page), { message: `Desk: ${title}` }).toEqual([]);
  });
  await clearDrawings(page);
});

test('Markets, Sectors and the wall show at most 2 decimals', async ({ page }) => {
  await view(page, /^Markets$/);
  await expect(page.getByRole('region', { name: 'Markets' })).toBeVisible();
  await expect.poll(() => overlong(page)).toEqual([]);
  await view(page, /^Sectors$/);
  const sectors = page.getByRole('region', { name: 'Sectors', exact: true });
  await expect(sectors).toBeVisible();
  await expect.poll(() => overlong(page)).toEqual([]);
  // The ETF lab (QB2b): its tables of weights, returns and costs; R² is a statistic (3).
  await sectors.getByRole('tab', { name: 'ETF lab' }).click();
  await expect(sectors.getByRole('table', { name: /against the portfolios/ })).toBeVisible({
    timeout: 30_000,
  });
  await expect.poll(() => overlong(page)).toEqual([]);
  // The other QB tabs (QB9's review): p, q and R² are statistics (3), the rest at most 2.
  for (const tab of ['Residuals', 'Portfolio', 'Relations', 'Universe']) {
    const button = sectors.getByRole('tab', { name: tab });
    await button.click();
    await expect(button).toHaveAttribute('aria-selected', 'true');
    await page.waitForTimeout(1_000);
    await expect.poll(() => overlong(page), { message: tab, timeout: 30_000 }).toEqual([]);
  }
  await page.goto('/#/wall');
  await expect(page.getByRole('region', { name: 'Wall', exact: true })).toContainText('6M +');
  await expect.poll(() => overlong(page)).toEqual([]);
});

test('the Planner and the Agents show at most 2 decimals', async ({ page }) => {
  await view(page, /^Planner$/);
  await expect(page.getByRole('region', { name: 'Planner' })).toBeVisible();
  await expect.poll(() => overlong(page)).toEqual([]);
  await view(page, /^Agents$/);
  const agents = page.getByRole('region', { name: 'Agents' });
  await expect(agents).toBeVisible();
  for (const tab of ['Recommendations', 'Ranking', 'Accounts', 'Paper agents', 'Reviews']) {
    await agents.getByRole('tab', { name: tab }).click();
    await expect.poll(() => overlong(page), { message: tab }).toEqual([]);
  }
});

/** A value with more digits than any screen may show: a screen that skips `format` fails. */
const long = (x: number) => x + 0.000_123_456_7;

/** NT7's log as the Agent tab reads it, every fraction long: a run and one proposal. */
function agentLog() {
  const sample = (n: number, mean: number) => ({
    n, dates: n, mean_net: long(mean), mean_gross: long(mean + 0.001), median_net: long(mean),
    hit_rate: long(0.6), hit_ci: { low: long(0.5), high: long(0.7) }, edge: long(mean - 0.001),
    t: long(2.5), mean_ci: { low: long(0.001), high: long(0.02) },
    edge_ci: { low: long(0), high: long(0.019) }, p: long(0.0123),
  }); // prettier-ignore
  const family = {
    candidates: 1000,
    finalists: 20,
    tried: 3000,
    holdout_family: 60,
    holdout_runs: 3,
  };
  const evidence = {
    discovery: sample(120, 0.012), holdout: sample(40, 0.009), double_cost_net: long(0.007),
    folds: 5, folds_positive: 4,
    years: [{ label: '2025', n: 40, mean_net: long(0.008), hit_rate: long(0.6) }],
    regimes: [{ label: 'Bull', n: 30, mean_net: long(0.01), hit_rate: long(0.62) }],
    symbols: 4, symbols_positive: long(0.75), q: long(0.0456), stepm: true, spa_p: long(0.031),
    dsr: long(0.962), survived: true, why_not: null,
    follow_up: { trades: 12, wins: 8, mean_net: long(0.006), best: long(0.04),
      worst: long(-0.02), total: long(0.072) },
  }; // prettier-ignore
  const set = { kind: 'symbols', symbols: ['AAPL', 'MSFT'] };
  const run = {
    id: 'r1', started: '2026-12-14T10:00:00Z', finished: '2026-12-14T10:01:00Z', nightly: false,
    request: { set, side: 'long', goal: '', qb8: false, templates: ['level'] }, horizon: 10,
    holdout_pct: 30, holdout_from: 1_735_689_600, seeded: 'The templates asked', family,
    proposals: ['p1'], set_size: 2, studied: 2, notes: [], survivorship: null,
    finalists: [{ title: 'Price above SMA(50)', expression: 'close > sma(50)',
      evidence: { ...evidence, survived: false, why_not: 'q above the FDR' } }],
  }; // prettier-ignore
  const proposal = {
    id: 'p1', run: 'r1', created: '2026-12-14T10:00:00Z', title: 'RSI(14) below 30',
    expression: 'rsi(14) < 30', filters: { indicators: [], groups: [] }, set, side: 'long',
    horizon: 10, holdout_from: 1_735_689_600, evidence, family, luck: ['Chosen from many.'],
    state: 'proposed', flagged: false, watcher: null, decided: null,
  }; // prettier-ignore
  return { runs: [run], proposals: [proposal] };
}

test('the watch board, Follow-ups, Events and Agent show at most 2 decimals (NT8)', async ({
  page,
}) => {
  test.setTimeout(240_000);
  // Nothing fires on the offline E2E data: Follow-ups and the agent's log are served, long.
  await page.route('**/api/follow-ups', async (route) => {
    const record = { alert_id: 'w1', title: TRADE.title, kind: 'watcher', n: 24, live: 1,
      fired_while_open: 2, too_few: false, minimum: 20, mean_net: long(0.0081),
      mean_ci: { low: long(-0.0042), high: long(0.0197) }, win_rate: long(0.5833),
      win_ci: { low: long(0.388), high: long(0.755) }, mean_r: long(0.41),
      r_ci: { low: long(-0.22), high: long(1.02) }, hit_rate: long(0.5417),
      hit_ci: { low: long(0.351), high: long(0.72) }, hold: long(0.0052), random: long(0.0011),
      random_n: 2000 }; // prettier-ignore
    const trade = { ...TRADE, gross: long(TRADE.gross), net: long(TRADE.net), best: long(0.0301) };
    await route.fulfill({ json: { trades: [trade], records: [record] } });
  });
  await page.route('**/api/research/agent/log', (route) => route.fulfill({ json: agentLog() }));
  const made = (await (await page.request.post('/api/alerts', { data: WATCHER })).json()) as {
    id: string;
  };
  try {
    // The board: a row and its conditions (a real watcher on the E2E bars).
    await page.keyboard.press('Alt+Shift+8');
    const board = page.getByRole('region', { name: 'Watch board', exact: true });
    const row = board.getByRole('row').filter({ hasText: 'AAPL' });
    await expect(row).toContainText(/σ|None: the rule holds/, { timeout: 30_000 });
    await row.getByRole('button', { name: /^(Met|Not met)/ }).click();
    await expect(board.getByRole('table', { name: 'Conditions' })).toBeVisible();
    await expect.poll(() => overlong(page), { message: 'board' }).toEqual([]);

    // Follow-ups: an open trade and a record (the chart's side panel).
    await view(page, /^Chart$/);
    await page
      .getByRole('toolbar', { name: 'Sidebar widgets' })
      .getByRole('button', { name: 'Show alerts' })
      .click();
    await page.getByRole('tab', { name: 'Follow-ups' }).click();
    await expect(page.getByRole('region', { name: 'Records' })).toBeVisible();
    await expect.poll(() => overlong(page), { message: 'follow-ups' }).toEqual([]);

    // Events: a study run on the E2E bars.
    await view(page, /^Sectors$/);
    const research = page.getByRole('region', { name: 'Sectors', exact: true });
    await research.getByRole('tab', { name: 'Events' }).click();
    await research.getByRole('textbox', { name: 'Symbols' }).fill('AAPL');
    await research.getByRole('checkbox', { name: 'Mon', exact: true }).check();
    await research.getByRole('button', { name: 'Run the study' }).click();
    await expect(research.getByLabel('The study')).toContainText('1 studied of 1', {
      timeout: 120_000,
    });
    await expect.poll(() => overlong(page), { message: 'events' }).toEqual([]);

    // Agent: the run, its finalists and a proposal card.
    await research.getByRole('tab', { name: 'Agent' }).click();
    await expect(research.getByText('RSI(14) below 30').first()).toBeVisible();
    await expect.poll(() => overlong(page), { message: 'agent' }).toEqual([]);
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

/** Settings › Numbers (DEF1): open it on the gear. */
async function numbers(page: Page) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Numbers' }).click();
  return dialog;
}

test('Settings › Numbers: the preview and the app change at once, and app.db keeps it', async ({
  page,
}) => {
  const dialog = await numbers(page);
  const row = dialog.getByRole('row', { name: /^Number / });
  await expect(row).toContainText('−2.35');
  await dialog.getByRole('combobox', { name: 'Negative numbers' }).selectOption('parens');
  await expect(row).toContainText('(2.35)');
  await dialog.getByRole('combobox', { name: 'Prices' }).selectOption('fixed');
  await dialog.getByRole('combobox', { name: 'Price digits' }).selectOption('4');
  await page.keyboard.press('Escape');
  // The chart's legend writes its prices with 4 digits now, without a reload.
  await expect(page.getByLabel('Price legend')).toContainText(/\d\.\d{4}(?!\d)/);
  await expect
    .poll(async () => {
      const doc = (await (await page.request.get('/api/settings')).json()) as {
        settings: { numbers: { negative: string; price_digits: number } };
      };
      return [doc.settings.numbers.negative, doc.settings.numbers.price_digits];
    })
    .toEqual(['parens', 4]);
  // A browser with nothing stored opens on the saved settings.
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  await expect(page.getByLabel('Price legend')).toContainText(/\d\.\d{4}(?!\d)/);
  await expect((await numbers(page)).getByRole('row', { name: /^Number / })).toContainText(
    '(2.35)',
  );
});

test('the 2-digit rule holds whatever the number settings', async ({ page }) => {
  const dialog = await numbers(page);
  await dialog.getByRole('combobox', { name: 'Rounding' }).selectOption('trunc');
  await dialog.getByRole('combobox', { name: 'Thousands separator' }).selectOption('space');
  await dialog.getByRole('combobox', { name: 'Large numbers' }).selectOption('10K');
  await dialog.getByRole('combobox', { name: 'Zero' }).selectOption('bare');
  await dialog.getByRole('combobox', { name: 'Negative numbers' }).selectOption('red');
  await page.keyboard.press('Escape');
  await expect.poll(() => overlong(page)).toEqual([]);
  await openTab(page, 'Statistics');
  // The seasonality's p values come a moment later: counted once they are there.
  await expect(page.getByRole('table', { name: 'Turn of month' })).toBeVisible();
  await expect.poll(() => overlong(page), { message: 'Statistics' }).toEqual([]);
});
