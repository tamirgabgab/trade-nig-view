import { join } from 'node:path';

import { expect, test, type Page } from '@playwright/test';

import { pastTrendAccount, removeModel, saveEdgeModel, SYMBOLS } from './agentModel.ts';
import { drawnDesk } from './deskScan.ts';
import {
  block,
  claudeOn,
  clearDrawings,
  clearLedger,
  freshStart as reset,
  openDetails,
  openTab,
  reload,
} from './fixtures.ts';
import { TRADE } from './followUpTrade.ts';
import { foldOf, GATE, LANES, measure, undo, WATCHER } from './guideWalk.ts';
import {
  LEDGER_CSV,
  seedEmployer,
  seedLedger,
  seedDecisions,
  seedMonthly,
  seedPapers,
  seedSales,
  seedYearEnd,
  taxYear,
  seedIncome,
} from './ledgerSeed.ts';
import { stubLessons } from './lessonsStub.ts';
import { lineOf, watchMachine } from './machines.ts';

/**
 * The user guide's screenshots (docs/guide/img), taken on the E2E data at 1280 px and twice the
 * pixels, in the default dark theme. Only `scripts/guide-shots` runs them (GUIDE_SHOTS=1); CI
 * checks that every picture a chapter names exists (backend/tests/unit/test_guide.py), not its
 * pixels, since fonts differ between machines.
 */
const IMG = join(import.meta.dirname, '..', '..', 'docs', 'guide', 'img');

test.skip(!process.env['GUIDE_SHOTS'], 'run by scripts/guide-shots only');

// The built page is ready before its bars (ADR 0207): a click on the chart waits for them.
async function freshStart(page: Page) {
  await reset(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
}
test.use({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 2 });

async function chartWithIndicators(page: Page) {
  await freshStart(page);
  const canvas = page.getByTestId('chart-canvas');
  await canvas.waitFor();
  for (const query of ['sma', 'rsi']) {
    await canvas.click();
    await page.keyboard.press('/');
    await page.keyboard.type(query);
    await page.getByRole('dialog', { name: 'Indicators' }).getByRole('option').first().waitFor();
    await page.keyboard.press('Enter');
  }
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
}

const shot = (name: string) => ({
  path: join(IMG, `${name}.png`),
  animations: 'disabled' as const,
});

test('equity compare', async ({ page }) => {
  await freshStart(page);
  await openTab(page, 'Equity compare');
  const sidebar = page.getByRole('complementary', { name: 'Watchlist and details' });
  await sidebar.getByRole('button', { name: 'Pick on chart' }).click();
  const canvas = await page.getByTestId('chart-canvas').boundingBox();
  if (canvas === null) throw new Error('no chart');
  await page.mouse.click(canvas.x + canvas.width * 0.45, canvas.y + canvas.height * 0.3);
  await sidebar.getByRole('table', { name: 'The three buyers' }).waitFor();
  await sidebar.getByRole('checkbox', { name: 'Regular break-even' }).check();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(800);
  await page.screenshot(shot('equity-compare'));
});

test('equity sweep', async ({ page }) => {
  await freshStart(page);
  await openTab(page, 'Equity compare');
  const sidebar = page.getByRole('complementary', { name: 'Watchlist and details' });
  await sidebar.getByRole('radio', { name: 'Sweep', exact: true }).click();
  await sidebar.getByRole('combobox', { name: 'And' }).selectOption('holding');
  await sidebar.getByRole('spinbutton', { name: 'Sweep step' }).fill('10');
  await sidebar.getByRole('spinbutton', { name: 'Sweep step' }).press('Enter');
  await sidebar.getByRole('spinbutton', { name: 'And step' }).fill('3');
  await sidebar.getByRole('spinbutton', { name: 'And step' }).press('Enter');
  await sidebar.getByRole('button', { name: 'Run sweep' }).click();
  await page.getByRole('region', { name: 'Equity sweep results' }).waitFor();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(800);
  await page.screenshot(shot('equity-sweep'));
});

test('the calendar', async ({ page }) => {
  // LP1: the month of the fixtures' events (e2e/data/calendar), today marked.
  await page.clock.setFixedTime(new Date('2026-11-16T15:00:00Z'));
  await freshStart(page);
  await page.getByRole('button', { name: 'Open calendar' }).click();
  await expect(page.getByText('Nov 2026')).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot(shot('calendar'));
});

// WV6's picture: the day of the seeded sale.
test('the page of a day', async ({ page }) => {
  await freshStart(page);
  await seedDecisions(page);
  await page.goto('/#/day/2025-04-07');
  await page.getByRole('table', { name: 'What moved it' }).waitFor();
  await page.getByRole('group', { name: 'Your note' }).waitFor();
  await page.mouse.move(0, 0);
  await page.screenshot(shot('day'));
  await clearLedger(page);
});

// WV7's picture: a symbol held, with a thesis and a note.
test('the page of a symbol', async ({ page }) => {
  await freshStart(page);
  await seedDecisions(page);
  await page.request.post('/api/ledger/theses/AAPL', {
    data: { why: 'Sells more services every year', sell_when: 'Services stop growing', review: '2027-06-01' },
  }); // prettier-ignore
  await page.request.put('/api/symbol-notes/AAPL', { data: { note: 'Watch the gross margin' } });
  await page.goto('/#/symbol/AAPL');
  await reload(page); // the note was written behind the page's back
  const symbol = page.getByRole('region', { name: 'Symbol', exact: true });
  await symbol.getByRole('table', { name: 'What you hold' }).waitFor();
  await symbol.getByText('Services stop growing').waitFor();
  await symbol.getByText('Watch the gross margin').waitFor();
  await symbol.getByRole('group', { name: 'Headlines' }).getByRole('link').first().waitFor();
  await page.mouse.move(0, 0);
  await page.screenshot(shot('symbol'));
  await page.request.delete('/api/symbol-notes/AAPL');
  await clearLedger(page);
});

// WV8's picture: a holding's value, two steps down from the portfolio's.
test('where a number comes from', async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  await page.goto('/#/portfolio/holdings');
  const portfolio = page.getByRole('region', { name: 'Portfolio', exact: true });
  await portfolio.getByRole('row', { name: /AAPL Select/ }).waitFor();
  await portfolio
    .locator('[data-explained]')
    .first()
    .click({ modifiers: ['Alt'] });
  const box = page.getByRole('dialog', { name: /^Where / });
  await box.getByRole('button', { name: /^AAPL/ }).click();
  await box.getByText('= Units × Close × Dollar rate').waitFor();
  await page.mouse.move(0, 0);
  await page.screenshot({ ...shot('explain'), clip: { x: 0, y: 40, width: 1000, height: 560 } });
  await clearLedger(page);
});

test('the quick look', async ({ page }) => {
  await freshStart(page);
  await page.request.put('/api/symbol-notes/NVDA', { data: { note: 'Trim above $900' } });
  await page.goto('/');
  const row = page.locator('tr[data-symbol="NVDA"]');
  await expect(row).toContainText('%');
  await page.waitForLoadState('networkidle'); // the list has stopped moving
  await row.hover();
  const card = page.getByRole('region', { name: 'Quick look: NVDA' });
  await expect(card.locator('polyline')).toBeVisible();
  await page.screenshot({
    ...shot('quick-look'),
    clip: { x: 440, y: 40, width: 840, height: 520 },
  });
  await page.request.delete('/api/symbol-notes/NVDA');
});

test('the second window', async ({ page }) => {
  // DH7: the chart that follows, on its own interval.
  await freshStart(page);
  const second = await page.context().newPage();
  await second.goto('/?window=follow#/chart');
  await second.getByRole('button', { name: '1 week', exact: true }).click();
  await second.getByRole('button', { name: 'What follows' }).click();
  await second.getByRole('menuitemcheckbox', { name: 'Its crosshair too' }).hover();
  await second.waitForTimeout(600);
  await second.screenshot(shot('second-window'));
  await second.close();
});

test('today', async ({ page }) => {
  // UT5, DH6: the portfolio, what is ahead and a goal, then what is new.
  await freshStart(page);
  await seedLedger(page);
  await seedEmployer(page);
  await page.getByRole('button', { name: 'Open today' }).click();
  await page
    .getByRole('group', { name: /^Portfolio · / })
    .getByText('AAPL')
    .first()
    .waitFor();
  await page.getByRole('group', { name: 'Goals' }).getByText('months left').waitFor();
  await page.getByRole('img', { name: /Put in at/ }).waitFor();
  await page.mouse.move(0, 0);
  await page.screenshot(shot('today'));
});

test('the status page', async ({ page }) => {
  // DH8: the services of this offline server, as they are with a network and one fault.
  await freshStart(page);
  const NOW = Date.now() / 1000;
  await page.route('**/api/health', async (route) => {
    const body = (await (await route.fetch()).json()) as object;
    await route.fulfill({ json: { ...body, offline: false, attention: 1 } });
  });
  await page.route('**/api/status', async (route) => {
    const body = (await (await route.fetch()).json()) as { services: { id: string }[] };
    const seen: Record<string, object> = {
      history: { state: 'working', detail: 'Everything asked for is here', last: NOW },
      news: {
        state: 'failed',
        detail: '',
        error: 'The connection timed out',
        help: 'It tries again by itself. If it goes on, check the internet connection and Alpaca\u2019s keys',
        last: NOW - 3000,
        next: NOW + 240,
        since: NOW - 1500,
      },
      calendar: { state: 'working', detail: '', last: NOW - 40 },
      halts: { state: 'working', detail: 'Connected', last: NOW },
      telegram: { state: 'off', detail: 'The bot is not set up (scripts/telegram-setup)' },
      accounts: { state: 'working', detail: '', last: NOW - 20 },
      guard: {
        state: 'working',
        detail: 'The last session\u2019s closes were checked',
        last: NOW - 50_000,
        next: NOW + 38_000,
      },
      backups: {
        state: 'working',
        detail: 'Here and in the second folder',
        last: NOW - 30_000,
        next: NOW + 56_400,
      },
    };
    const services = body.services.map((s) => ({ ...s, ...seen[s.id] }));
    await route.fulfill({ json: { ...body, attention: 1, services } });
  });
  await page.getByRole('button', { name: /^1 background service needs attention/ }).click();
  await page.getByRole('group', { name: 'Needs attention' }).waitFor();
  await page.mouse.move(0, 0);
  await page.screenshot(shot('status'));
});

test('the monthly report', async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  await reload(page);
  await openTab(page, 'Portfolio');
  await page.getByRole('button', { name: 'Monthly report' }).click();
  const dialog = page.getByRole('dialog', { name: 'Monthly report' });
  await dialog.getByRole('button', { name: 'Print', exact: true }).waitFor();
  await dialog.screenshot(shot('monthly-report'));
  await clearLedger(page);
});

test('the watcher dialog', async ({ page }) => {
  await freshStart(page);
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show alerts' })
    .click();
  await page.getByRole('tab', { name: 'Watchers' }).click();
  await page.getByRole('button', { name: 'Create watcher' }).first().click();
  const dialog = page.getByRole('dialog', { name: 'Create watcher' });
  await dialog.getByRole('combobox', { name: 'Watcher template' }).selectOption({ index: 1 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await dialog.screenshot(shot('watcher'));
});

test('a state machine watcher', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 1040 }); // the drawing and the fields under it
  await freshStart(page);
  await openTab(page, 'Alerts');
  await page.getByRole('tab', { name: 'Watchers' }).click();
  await page.getByRole('button', { name: 'Create watcher' }).first().click();
  const dialog = page.getByRole('dialog', { name: 'Create watcher' });
  await dialog.getByRole('combobox', { name: 'Watcher rule kind' }).selectOption('machine');
  await dialog.getByRole('combobox', { name: 'Watcher template' }).selectOption({ index: 1 });
  const drawing = dialog.getByRole('group', { name: 'State machine' });
  await expect(lineOf(drawing, '1 0')).toContainText(/\d+$/); // counted
  await lineOf(drawing, '1 0').click();
  await expect(dialog.getByRole('group', { name: 'State 1', exact: true })).toContainText(
    'A price',
  );
  await drawing.evaluate((e) => {
    e.scrollIntoView();
  });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await dialog.screenshot(shot('watcher-machine'));
});

test('the follow-ups tab', async ({ page }) => {
  // NT4: nothing fires on the offline E2E data, so the tab is served one open trade and a record.
  await page.route('**/api/follow-ups', async (route) => {
    const record = { alert_id: 'w1', title: TRADE.title, kind: 'watcher', n: 24, live: 1,
      fired_while_open: 2, too_few: false, minimum: 20, mean_net: 0.0081,
      mean_ci: { low: -0.0042, high: 0.0197 }, win_rate: 0.5833, win_ci: { low: 0.388, high: 0.755 },
      mean_r: 0.41, r_ci: { low: -0.22, high: 1.02 }, hit_rate: 0.5417,
      hit_ci: { low: 0.351, high: 0.72 }, hold: 0.0052, random: 0.0011, random_n: 2000 }; // prettier-ignore
    await route.fulfill({ json: { trades: [TRADE], records: [record] } });
  });
  await freshStart(page);
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show alerts' })
    .click();
  await page.getByRole('tab', { name: 'Follow-ups' }).click();
  await page
    .getByRole('region', { name: 'Records' })
    .getByText(/^Mean /)
    .waitFor();
  await page.mouse.move(0, 0);
  await page
    .getByRole('complementary', { name: 'Watchlist and details' })
    .screenshot(shot('follow-ups'));
});

test('the screener', async ({ page }) => {
  await freshStart(page);
  await openTab(page, 'Screener');
  const screener = page.getByRole('region', { name: 'Screener' });
  await screener.getByRole('button', { name: 'Add row' }).click();
  await screener
    .getByRole('combobox', { name: 'Row 1.2: left' })
    .selectOption('Volume ÷ 20-day mean');
  await screener.getByRole('button', { name: 'Run screen' }).click();
  await expect(screener.getByRole('table', { name: 'Screen results' })).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot(shot('screener'));
});

test('the watch board', async ({ page }) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: WATCHER })).json()) as {
    id: string;
  };
  try {
    await openTab(page, 'Watch board');
    const board = page.getByRole('region', { name: 'Watch board', exact: true });
    await board
      .getByRole('row')
      .filter({ hasText: 'AAPL' })
      .getByRole('button', { name: /^(Met|Not met)/ })
      .click();
    await expect(board.getByRole('table', { name: 'Conditions' })).toBeVisible();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('watch-board'));
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('the Logic analyzer', async ({ page }) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  try {
    await openTab(page, 'Alerts');
    await page.getByRole('tab', { name: 'Watchers' }).click();
    await page.getByRole('button', { name: `Logic analyzer: ${LANES.title}` }).click();
    const lanes = page.getByRole('region', { name: 'Logic analyzer' });
    await foldOf(lanes, GATE).click();
    await expect(lanes.locator('[data-lane]')).toHaveCount(9);
    // A group in a colour of its own, and its two rows as one bus (LK9b).
    const editor = page.getByRole('dialog', { name: /^Edit lane: / });
    await lanes.getByRole('button', { name: 'Edit lane: any of' }).click();
    await editor.getByLabel('Color').fill('#ff9800');
    await page.keyboard.press('Escape');
    await lanes.getByRole('button', { name: /^Edit lane: RSI 14/ }).click();
    await editor.getByRole('checkbox', { name: /^Price > SMA 20/ }).check();
    await expect(lanes.locator('[data-lane]')).toHaveCount(8);
    await page.getByText('No alert has fired yet.').click(); // closes it, with no focus ring
    await page.mouse.move(0, 0);
    await page.screenshot(shot('logic-analyzer'));
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('find a condition', async ({ page }) => {
  await freshStart(page);
  await page.keyboard.press('Control+f');
  await page.keyboard.type('rsi(14) < 30');
  const status = page.getByRole('search').getByRole('status');
  await expect(status).toHaveText(/found$/);
  for (let k = 0; k < 9; k++) await page.keyboard.press('Shift+Enter');
  await expect(status).toHaveText('47 of 55 · 20/01/2025');
  await page.mouse.move(0, 0);
  await page.screenshot(shot('find'));
});

test('the cursors, and an earlier period', async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await openTab(page, 'Data window');
  await page.getByRole('button', { name: 'Place cursors A and B' }).click();
  await page.mouse.move(0, 0);
  await page.screenshot(shot('cursors'));
  await page.getByRole('button', { name: 'Remove the cursors' }).click();
  await openTab(page, 'Watchlist');
  await page.getByRole('button', { name: 'Compare with another symbol' }).click();
  await page.getByRole('button', { name: 'An earlier period of AAPL…' }).click();
  await page.getByRole('button', { name: 'Draw the period' }).click();
  await page.getByRole('button', { name: '1 year', exact: true }).click();
  await expect(page.getByRole('list', { name: 'Earlier periods' })).toContainText('now');
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('period'));
});

test('the Phase plane', async ({ page }) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  try {
    await openTab(page, 'Phase plane');
    const side = page.locator('#side-panel');
    await side.getByLabel('Show').selectOption(LANES.title);
    await expect(side.locator('[data-last]')).toBeVisible();
    await expect(side.getByRole('list', { name: 'Held as on the last bar' })).toBeVisible();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('phase-plane'));
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('the Schematic', async ({ page }) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  try {
    await openTab(page, 'Schematic');
    const side = page.locator('#side-panel');
    await side.locator('[data-block]').filter({ hasText: 'at least 2 of 3' }).click();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('schematic'));
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('the Schematic of a state machine', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await freshStart(page);
  const id = await watchMachine(page, 'breakout_pullback', { title: 'Breakout and pullback' });
  try {
    await openTab(page, 'Alerts');
    await page.getByRole('tab', { name: 'Watchers' }).click();
    await page.getByRole('button', { name: 'Logic analyzer: Breakout and pullback' }).click();
    await openTab(page, 'Schematic');
    const side = page.locator('#side-panel');
    await expect(side.getByText(/^Counted on AAPL/)).toBeVisible();
    await lineOf(side, '1 0').click();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('schematic-machine'));
  } finally {
    await page.request.delete(`/api/alerts/${id}`);
  }
});

test('an expression changed as a drawing', async ({ page }) => {
  await freshStart(page);
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  await page.keyboard.type('expression');
  const found = page.getByRole('dialog', { name: 'Indicators' });
  await expect(found.getByRole('option').first()).toContainText('Expression');
  await page.keyboard.press('Enter');
  await page.getByRole('button', { name: /^Edit settings: Expr/ }).click();
  await page.getByRole('button', { name: 'Edit Expression', exact: true }).click();
  const editor = page.getByRole('dialog', { name: 'Expression', exact: true });
  await editor
    .getByRole('textbox', { name: 'Expression text' })
    .fill('rsi(14) < 30 and close > sma(20) and held(volume > mean(volume, 20), 2)');
  const drawing = editor.getByRole('group', { name: 'Schematic of the expression' });
  await block(drawing, 'held(volume > mean(volume, 20), 2)').click();
  await page.keyboard.press('Delete');
  await expect(editor).toContainText('1 loose part');
  await editor.getByRole('button', { name: 'Remove the loose parts' }).click();
  await block(drawing, 'rsi(14) < 30').click();
  await expect(editor.getByRole('combobox', { name: 'Change to' })).toBeVisible();
  await editor.getByRole('textbox', { name: 'Expression text' }).scrollIntoViewIfNeeded();
  await page.mouse.move(0, 0);
  await page.screenshot(shot('schematic-editing'));
});

test('the chat panel', async ({ page }) => {
  // XY8 and XY9: a stubbed answer (the e2e backend has no key), in the backend's event format.
  await claudeOn(page);
  const sse = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;
  const usage = {
    model: 'claude-opus-5-5',
    calls: 2,
    input_tokens: 9120,
    output_tokens: 412,
    cache_read_tokens: 8800,
    cache_write_tokens: 0,
    cost_usd: 0.0452,
    task: 'chat',
    effort: 'medium',
    max_tokens: 16000,
  };
  const tool = { id: 't1', name: 'indicator', input: { symbol: 'AAPL', id: 'rsi' } };
  const result = '{"answer":{"id":"rsi","outputs":{"rsi":[55.2]}}}';
  const text =
    "AAPL's RSI(14) on the last daily bar is **55.20** (the `indicator` tool): neither " +
    'overbought (70) nor oversold (30). See [RSI](learn:rsi) for how it is computed.';
  const message = {
    role: 'assistant',
    at: 1,
    screen: false,
    parts: [
      { kind: 'tool', ...tool, ok: true, result },
      { kind: 'text', text },
    ],
    usage,
    stopped: false,
    error: null,
  };
  await page.route('**/api/assistant/chat', (route) =>
    route.fulfill({
      status: 200,
      headers: { 'Content-Type': 'text/event-stream' },
      body: [
        sse('start', { conversation_id: 1, title: "What is AAPL's RSI?" }),
        sse('done', { message }),
      ].join(''),
    }),
  );
  await freshStart(page);
  await page.getByRole('button', { name: 'Show claude chat' }).click();
  const panel = page.getByRole('region', { name: 'Claude chat' });
  const box = panel.getByRole('textbox', { name: 'Ask Claude' });
  await expect(box).toBeEnabled();
  await box.fill("What is AAPL's RSI?");
  await box.press('Enter');
  await expect(panel.getByText(/about \$0\.05/)).toBeVisible();
  await page.mouse.move(0, 0);
  await page.getByRole('complementary', { name: 'Watchlist and details' }).screenshot(shot('chat'));
});

test('a chat proposal', async ({ page }) => {
  // XY10: a stubbed proposal (the e2e backend has no key), in the backend's event format.
  await claudeOn(page);
  const sse = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;
  const proposal = {
    id: 'toolu_1',
    kind: 'indicator',
    state: 'proposed',
    reason: 'A 21-day RSI smooths the swings of the last month.',
    symbol: null,
    basis: [
      { label: 'RSI(14) now', value: 55.2, tool: 'indicator' },
      { label: 'Overbought level', value: 70, tool: null },
    ],
    body: { id: 'rsi', params: { length: 21 } },
    error: null,
  };
  const text = 'Here is a slower RSI to add; nothing changes until you click Apply.';
  const message = {
    role: 'assistant',
    at: 1,
    screen: false,
    parts: [
      { kind: 'text', text },
      { kind: 'proposal', proposal },
    ],
    usage: null,
    stopped: false,
    error: null,
  };
  await page.route('**/api/assistant/chat', (route) =>
    route.fulfill({
      status: 200,
      headers: { 'Content-Type': 'text/event-stream' },
      body: [
        sse('start', { conversation_id: 1, title: 'A slower RSI?' }),
        sse('done', { message }),
      ].join(''),
    }),
  );
  await freshStart(page);
  await page.getByRole('button', { name: 'Show claude chat' }).click();
  const panel = page.getByRole('region', { name: 'Claude chat' });
  const box = panel.getByRole('textbox', { name: 'Ask Claude' });
  await expect(box).toBeEnabled();
  await box.fill('A slower RSI?');
  await box.press('Enter');
  await expect(panel.getByRole('button', { name: 'Apply' })).toBeVisible();
  await page.mouse.move(0, 0);
  await page
    .getByRole('complementary', { name: 'Watchlist and details' })
    .screenshot(shot('chat-proposal'));
});

test('the chat proposes a paper agent’s variant', async ({ page }) => {
  await claudeOn(page);
  const sse = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;
  const part = (total: number, sharpe: number, deep: number, days: number) => ({
    days,
    total_return: total,
    sharpe,
    max_drawdown: deep,
  });
  const days = Array.from({ length: 60 }, (_, k) => 19_500 + k * 7);
  const curve = (drift: number) => days.map((_, k) => 1 + drift * k + 0.01 * Math.sin(k / 3));
  const proposal = {
    id: 'toolu_variant',
    kind: 'agent',
    state: 'proposed',
    reason: 'The v2 model has the better out-of-sample record on the same symbols.',
    symbol: null,
    basis: [],
    body: {
      agent_name: 'Position account',
      live: true,
      name: 'Position account · variant',
      definition: {},
      origin: { agent: 'a1', proposal: 'toolu_variant', sharpe: 1.02 },
      compared: {
        current: {
          out_of_sample: part(0.142, 0.84, -0.093, 640),
          holdout: part(0.031, 0.41, -0.06, 210),
        },
        proposed: {
          out_of_sample: part(0.188, 1.06, -0.081, 640),
          holdout: part(0.044, 0.62, -0.05, 210),
        },
        holdout_from: '2024-01-02',
        days,
        current_curve: curve(0.003),
        proposed_curve: curve(0.004),
        exact: true,
        sharpe: 1.02,
        variants: 2,
        dsr: 0.71,
      },
    },
    error: null,
  };
  const message = {
    role: 'assistant',
    at: 1,
    screen: false,
    parts: [
      {
        kind: 'text',
        text: 'Here is a variant of the account on the v2 model, with both records.',
      },
      { kind: 'proposal', proposal },
    ],
    usage: null,
    stopped: false,
    error: null,
  };
  await page.route('**/api/assistant/chat', (route) =>
    route.fulfill({
      status: 200,
      headers: { 'Content-Type': 'text/event-stream' },
      body: [
        sse('start', { conversation_id: 1, title: 'A better model?' }),
        sse('done', { message }),
      ].join(''),
    }),
  );
  await freshStart(page);
  await page.getByRole('button', { name: 'Show claude chat' }).click();
  const panel = page.getByRole('region', { name: 'Claude chat' });
  const box = panel.getByRole('textbox', { name: 'Ask Claude' });
  await expect(box).toBeEnabled();
  await box.fill('A better model?');
  await box.press('Enter');
  await expect(panel.getByRole('table', { name: 'Walk-forward and holdout' })).toBeVisible();
  await page.mouse.move(0, 0);
  await panel
    .getByRole('region', { name: /Claude's proposal/ })
    .screenshot(shot('chat-agent-variant'));
});

test('the portfolio’s charts over time (DH5)', async ({ page }) => {
  await freshStart(page);
  await seedIncome(page, await seedLedger(page));
  try {
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    await page.goto('/#/portfolio/allocation');
    await page.reload();
    const over = region.getByRole('region', { name: 'Allocation over time' });
    await over.getByRole('table').waitFor();
    await over.screenshot(shot('portfolio-allocation-days'));
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    const income = region.getByRole('region', { name: 'Income over time' });
    await income.getByRole('img').waitFor();
    await income.screenshot(shot('portfolio-income-months'));
  } finally {
    await clearLedger(page);
  }
});

test('the portfolio and a CSV import', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  const ledger = await seedLedger(page);
  // DH4: outside the accounts, for Net worth's picture.
  for (const data of [
    {
      name: 'Car',
      kind: 'vehicle',
      pace_pct: -12,
      values: [{ day: '2025-06-01', amount: 90_000 }],
    },
    { name: 'Gold', kind: 'valuables', values: [{ day: '2025-06-01', amount: 25_000 }] },
  ]) {
    await page.request.post('/api/ledger/assets', { data });
  }
  const loan = { name: 'Bank loan', day: '2025-06-01', amount: 60_000, months: 48, rate_pct: 6 };
  await page.request.post('/api/ledger/loans', { data: loan });
  try {
    await openTab(page, 'Portfolio');
    const region = page.getByRole('region', { name: 'Portfolio', exact: true });
    await region.getByRole('table', { name: 'Holdings' }).getByText('AAPL').waitFor();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('portfolio'));
    // QW5: the holdings as a map.
    await region.getByRole('radio', { name: 'Map' }).click();
    await region.getByRole('group', { name: /^Holdings by value/ }).waitFor();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('portfolio-map'));
    await region.getByRole('radio', { name: 'Table' }).click();
    await region.getByRole('button', { name: 'Import CSV' }).click();
    const dialog = page.getByRole('dialog', { name: 'Import CSV' });
    await dialog.getByLabel(/CSV file/).setInputFiles({
      name: 'bank.csv',
      mimeType: 'text/csv',
      // Its two buys are in the ledger already (UI2); one more is new.
      buffer: Buffer.from(`${LEDGER_CSV}08/01/2026,קנייה,AAPL,4,500,0,$\n`, 'utf8'),
    });
    await dialog.getByRole('combobox', { name: 'Kind “קנייה”' }).selectOption('buy');
    await dialog.getByRole('button', { name: 'Import 1 rows' }).waitFor();
    await dialog.getByRole('table', { name: 'Import preview' }).scrollIntoViewIfNeeded();
    await page.mouse.move(0, 0);
    await dialog.screenshot(shot('portfolio-import'));
    await page.keyboard.press('Escape');
    // RM1: the money needed, from AAPL and from each holding.
    await region.getByRole('button', { name: 'Simulate sale of AAPL' }).click();
    const sale = page.getByRole('dialog', { name: 'Simulate a sale: AAPL' });
    await sale.getByRole('radio', { name: 'Money I need' }).click();
    await sale.getByLabel('Needed after the fee and the tax (₪)').fill('150');
    await sale.getByRole('table', { name: 'The same money from each holding' }).waitFor();
    await page.mouse.move(0, 0);
    await sale.screenshot(shot('portfolio-sale'));
    await page.keyboard.press('Escape');
    // XY13: the Performance tab of the seeded account.
    await region.getByRole('tab', { name: 'Performance' }).click();
    await region.getByRole('table', { name: 'Returns by period' }).waitFor();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('portfolio-performance'));
    // XY14 and XY15: the allocation with targets and a plan, the risk, the income and tax.
    await page.request.put('/api/ledger/targets/holding', {
      data: { weights: { AAPL: 50, 'TEVA.TA': 20, 'NOBARS.TA': 10, Cash: 20 } },
    });
    await region.getByRole('tab', { name: 'Allocation' }).click();
    await region.getByRole('table', { name: 'Allocation by holding' }).waitFor();
    await region.getByRole('radio', { name: 'With sales' }).click();
    await region.getByRole('button', { name: 'Make plan' }).click();
    await region.getByLabel('Plan cost').waitFor();
    // The plan is under the chart over time: the click on it scrolled the table away.
    await region.getByRole('region', { name: 'Portfolio value' }).scrollIntoViewIfNeeded();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('portfolio-allocation'));
    await region.getByRole('tab', { name: 'Risk' }).click();
    await region.getByRole('table', { name: 'Warning rules' }).waitFor();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('portfolio-risk'));
    // RM6: the three lengths and their tests on the past, and the way to lose an amount.
    await region.getByRole('table', { name: 'The portfolio as it was' }).waitFor();
    await region
      .getByRole('region', { name: 'The VaR on the past' })
      .screenshot(shot('portfolio-var'));
    await region.getByRole('tab', { name: 'Stress' }).click();
    await region.getByRole('table', { name: 'The month', exact: true }).waitFor();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('portfolio-stress'));
    await region
      .getByRole('region', { name: 'Losing an amount' })
      .screenshot(shot('portfolio-reverse'));
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    await region.getByRole('form', { name: 'Loss carried from before the ledger' }).waitFor();
    // Above the securities: it pushed them down in the middle of their picture.
    await region.getByRole('table', { name: 'What it costs' }).waitFor();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('portfolio-income'));
    await region
      .getByRole('region', { name: 'Securities and their issuers' })
      .screenshot(shot('portfolio-securities'));
    await region.getByRole('tab', { name: 'Net worth' }).click();
    await region.getByRole('table', { name: 'Net worth today' }).waitFor();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('portfolio-net-worth'));
    await region
      .getByRole('region', { name: 'Net worth chart' })
      .screenshot(shot('portfolio-net-worth-parts'));
    // RM2: a year with a gain, and a holding at a loss.
    await seedYearEnd(page, ledger);
    await page.reload();
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    const list = region.getByRole('region', { name: 'Year-end list' });
    await list.getByRole('checkbox', { name: /^Count MSFT/ }).waitFor();
    const taxYearPage = region.getByRole('region', { name: 'The tax year', exact: true });
    await taxYearPage.getByText(/at a loss, sold today/).waitFor();
    await taxYearPage.getByRole('table', { name: 'Now, or wait' }).waitFor();
    await page.setViewportSize({ width: 1280, height: 1500 }); // the whole section in one picture
    await page.mouse.move(0, 0);
    await taxYearPage.screenshot(shot('portfolio-tax-year'));
    await taxYearPage
      .getByRole('button', { name: /^Both sides of MSFT/ })
      .first()
      .click();
    const sides = taxYearPage.getByRole('region', { name: /^Both sides of MSFT/ });
    await sides.getByRole('table').waitFor();
    await sides.screenshot(shot('portfolio-now-or-wait'));
    await list.screenshot(shot('portfolio-year-end'));
    // RM3: the sales of an account abroad, last year.
    await clearLedger(page);
    await seedPapers(page);
    await page.reload();
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    const papers = region.getByRole('region', { name: 'Tax papers' });
    await papers.getByRole('combobox', { name: 'Tax year' }).selectOption(String(taxYear() - 1));
    await papers.getByRole('table', { name: /^Form 1325: July–December/ }).waitFor();
    await page.mouse.move(0, 0);
    await papers.screenshot(shot('portfolio-tax-papers'));
    // RM7: the same money elsewhere, on a portfolio of three years.
    await clearLedger(page);
    await seedDecisions(page);
    await page.reload();
    await region.getByRole('tab', { name: 'Decisions' }).click();
    await region.getByRole('table', { name: 'Year by year' }).waitFor();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('portfolio-decisions'));
    // WV5: the way to the value, and the days of a year with a fund's balance.
    await region
      .getByRole('region', { name: 'Where the value comes from' })
      .screenshot(shot('portfolio-way'));
    await region.getByRole('tab', { name: 'Performance' }).click();
    const days = region.getByRole('region', { name: 'Day by day' });
    await days.getByRole('combobox', { name: 'Year' }).selectOption('2025');
    await page.mouse.move(0, 0);
    await days.screenshot(shot('portfolio-days'));
    // RM8: eleven sales, and what they and the funds cost.
    await clearLedger(page);
    await seedSales(page);
    await page.reload();
    await region.getByRole('tab', { name: 'Decisions' }).click();
    await region.getByRole('table', { name: 'Each sale' }).waitFor();
    await page.mouse.move(0, 0);
    await region
      .getByRole('region', { name: 'After each sale' })
      .screenshot(shot('portfolio-after-sales'));
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    await region.getByRole('table', { name: "Funds' yearly fees" }).waitFor();
    await page.mouse.move(0, 0);
    await region.getByRole('region', { name: 'What it costs' }).screenshot(shot('portfolio-costs'));
    await region
      .getByRole('region', { name: "Funds' yearly fees" })
      .screenshot(shot('portfolio-fund-fees'));
    // RM9: two theses, and a rule over two years of monthly buys.
    await clearLedger(page);
    await seedMonthly(page);
    for (const [symbol, why, sell_when] of [
      ['NVDA', 'Its chips lead the market', 'Its margin falls two years in a row'],
      ['MSFT', 'Subscriptions that renew themselves', 'The cloud stops growing'],
    ] as const) {
      await page.request.post(`/api/ledger/theses/${symbol}`, { data: { why, sell_when } });
    }
    await page.request.put('/api/ledger/rules/rise', { data: { value: 5 } });
    await page.setViewportSize({ width: 1280, height: 1500 }); // the whole section in one picture
    await page.reload();
    await region.getByRole('tab', { name: 'Holdings' }).click();
    await region.getByRole('table', { name: 'Theses' }).waitFor();
    await page.mouse.move(0, 0);
    await region.getByRole('region', { name: 'Theses' }).screenshot(shot('portfolio-theses'));
    await region.getByRole('tab', { name: 'Decisions' }).click();
    await region.getByRole('radio', { name: 'Before it' }).click();
    await region.getByRole('radio', { name: '1 month', exact: true }).click();
    await region.getByRole('table', { name: 'Trades that broke a rule' }).waitFor();
    await page.mouse.move(0, 0);
    await region.getByRole('region', { name: 'My rules' }).screenshot(shot('portfolio-rules'));
    // RM10: the employer's shares and a goal beside them.
    await seedEmployer(page);
    await page.reload();
    await region.getByRole('tab', { name: 'Holdings' }).click();
    await region.getByRole('table', { name: 'Employer’s shares' }).waitFor();
    await page.mouse.move(0, 0);
    await region
      .getByRole('region', { name: 'Employer’s shares' })
      .screenshot(shot('portfolio-employer'));
    await page.setViewportSize({ width: 1280, height: 800 });
    await region.getByRole('tab', { name: 'Goals' }).click();
    await region.getByRole('table', { name: 'Odds of Home' }).waitFor();
    await region.getByRole('button', { name: 'Show the way to Home' }).click(); // RM11
    await region.getByRole('img', { name: /^The way to Home/ }).waitFor();
    await page.setViewportSize({ width: 1280, height: 1000 });
    await page.mouse.move(0, 0);
    await page.screenshot(shot('portfolio-goals'));
  } finally {
    await clearLedger(page);
  }
});

test('a Tel Aviv security found on Yahoo', async ({ page }) => {
  await freshStart(page);
  await page.getByRole('button', { name: /^Symbol search: / }).click();
  await page.getByRole('button', { name: 'Find a Tel Aviv security…' }).click();
  const dialog = page.getByRole('dialog', { name: 'Find a Tel Aviv security' });
  await dialog.getByRole('textbox').fill('Elbit');
  await dialog.getByRole('button', { name: 'Search Yahoo' }).click();
  await dialog.getByRole('button', { name: /^ESLT\.TA/ }).click();
  await dialog.getByRole('button', { name: 'Add ESLT.TA' }).waitFor();
  await page.mouse.move(0, 0);
  await dialog.screenshot(shot('tase-search'));
});

test('the chart', async ({ page }) => {
  await chartWithIndicators(page);
  await page.screenshot(shot('overview'));
  // The whole bar (UX13): at 1440 px nothing has moved to More yet.
  await page.setViewportSize({ width: 1440, height: 800 });
  await page.waitForTimeout(500);
  await page.getByRole('toolbar', { name: 'App toolbar' }).screenshot(shot('top-toolbar'));
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.waitForTimeout(500);
  await page.getByRole('toolbar', { name: 'Drawing tools' }).screenshot(shot('drawing-toolbar'));
  await page
    .getByRole('contentinfo', { name: 'Chart range and scale' })
    .screenshot(shot('bottom-bar'));
  await page
    .getByRole('complementary', { name: 'Watchlist and details' })
    .screenshot(shot('sidebar'));
  // The rail with its names and More tabs open (UT2); back to the icons after.
  const rail = page.getByRole('toolbar', { name: 'Sidebar widgets' });
  await rail.getByRole('button', { name: 'Show names' }).click();
  await rail.getByRole('button', { name: 'More tabs' }).click();
  await page.getByRole('menu', { name: 'More tabs' }).waitFor();
  await page.waitForTimeout(300);
  await page.screenshot({
    ...shot('rail-names'),
    clip: { x: 760, y: 40, width: 520, height: 760 },
  });
  await page.keyboard.press('Escape');
  await rail.getByRole('button', { name: 'Hide names' }).click();
  // Strategy at half the window in two columns, the watchlist below it (UT3).
  await openTab(page, 'Strategy');
  await page.getByRole('button', { name: 'Open below' }).click();
  await page
    .getByRole('menu', { name: 'Open below' })
    .getByRole('menuitemcheckbox', { name: 'Watchlist' })
    .click();
  await page.waitForTimeout(800);
  await page.screenshot(shot('sidebar-split'));
  await page.getByRole('button', { name: 'Close Watchlist' }).click();

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings'));
  // Settings › Appearance with the interface's look (DEF3).
  await page.getByRole('tab', { name: 'Appearance' }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-appearance'));
  // Settings › Chart: the look of every chart and the default chart (DEF4).
  await page.getByRole('tab', { name: 'Chart' }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-chart'));
  // Settings › Numbers with its preview (DEF1).
  await page.getByRole('tab', { name: 'Numbers' }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-numbers'));
  // Settings › Dates & time and Currency with their previews (DEF2).
  await page.getByRole('tab', { name: 'Dates & time' }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-dates'));
  await page.getByRole('tab', { name: 'Currency' }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-currency'));
  // Settings › Market data and Storage (DEF5).
  await page.getByRole('tab', { name: 'Market data' }).click();
  await page.getByRole('list', { name: 'Providers' }).waitFor();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-market-data'));
  await page.getByRole('tab', { name: 'Storage' }).click();
  await page.getByRole('button', { name: 'Clear the bars cache' }).waitFor();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-storage'));
  // Settings › Calculations and Backtests (DEF6).
  await page.getByRole('tab', { name: 'Calculations' }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-calculations'));
  await page.getByRole('tab', { name: 'Backtests' }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-backtests'));
  // Settings › Quant (QB1).
  await page.getByRole('tab', { name: 'Quant', exact: true }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-quant'));
  // Settings › Agents and Claude (DEF7).
  await page.getByRole('tab', { name: 'Agents', exact: true }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-agents'));
  await page.getByRole('tab', { name: 'Claude', exact: true }).click();
  await page.getByText(/^Estimated from list prices/).waitFor();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-claude'));
  // Settings › Notifications (NT1): Telegram's state (OFFLINE=1 on the E2E data) and the channels.
  await page.getByRole('tab', { name: 'Notifications', exact: true }).click();
  await page.getByText(/^Off: ChartLab runs with OFFLINE=1/).waitFor();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-notifications'));
  // Settings › Equity (DEF9).
  await page.getByRole('tab', { name: 'Equity', exact: true }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-equity'));
  // Settings › Portfolio (XY14, XY15).
  await page.getByRole('tab', { name: 'Portfolio', exact: true }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-portfolio'));
  // Settings › Tax (RM0).
  await page.getByRole('tab', { name: 'Tax', exact: true }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-tax'));
  // Settings › Day trading: every DT round's defaults (DT16).
  await page.getByRole('tab', { name: 'Day trading', exact: true }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-day-trading'));
  // Settings › Planner (DEF8).
  await page.getByRole('tab', { name: 'Planner', exact: true }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-planner'));
  // Settings › Indicators & drawings (DEF10).
  await page.getByRole('tab', { name: 'Indicators & drawings', exact: true }).click();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-tools'));
  // Settings › Keys & privacy and About (DEF11); the data folder's path (a user name on
  // Windows) is masked.
  await page.getByRole('tab', { name: 'Keys & privacy', exact: true }).click();
  await page.getByRole('list', { name: 'Keys' }).waitFor();
  await page.getByRole('dialog', { name: 'Settings' }).screenshot(shot('settings-privacy'));
  await page.getByRole('tab', { name: 'About', exact: true }).click();
  await page.getByText(/^3\.\d+\.\d+$/).waitFor();
  await page
    .getByRole('dialog', { name: 'Settings' })
    .screenshot({ ...shot('settings-about'), mask: [page.locator('dd code')] });
  await page.keyboard.press('Escape');

  await page.getByRole('button', { name: /^Chart grid: / }).click();
  await page.getByRole('menuitemradio', { name: 'Four charts' }).click();
  await page.waitForTimeout(1500);
  await page.screenshot(shot('several-charts'));
});

// Settings › Changed only (FL1): three changed settings, each with its Reset, and the sections' dots.
test('the phone', async ({ page, baseURL }) => {
  await freshStart(page);
  await seedLedger(page);
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Phone', exact: true }).click();
  await settings.getByRole('button', { name: 'Show a code' }).click();
  // The digits and the time are others at each run: masked.
  const code = settings.getByText(/^\d{4} \d{4}$/);
  await code.waitFor();
  const until = settings.getByText(/^It works once, until/);
  await settings.screenshot({ ...shot('settings-phone'), mask: [code, until] });
  const digits = await code.innerText();
  // The phone's first page, at the door's own address (e2e/data/serve_e2e.py).
  await page.setViewportSize({ width: 390, height: 560 });
  await page.goto((baseURL ?? '').replace('127.0.0.1', 'phone.localhost').replace('8010', '8011'));
  await page.getByRole('heading', { name: 'Pair this phone' }).waitFor();
  await page.screenshot(shot('phone-pair'));
  // Its app (PH2): Today with the amounts hidden, as it opens, and the holdings with them shown.
  await page.getByLabel('The code’s eight digits').fill(digits);
  await page.getByRole('button', { name: 'Pair this phone' }).click();
  await page.setViewportSize({ width: 390, height: 760 });
  await page.getByText('••••').first().waitFor();
  await page.waitForLoadState('networkidle');
  await page.screenshot(shot('phone-today'));
  await page.getByRole('button', { name: 'Portfolio', exact: true }).click();
  await page.getByRole('button', { name: 'Hide amounts' }).click();
  await page.getByRole('list', { name: 'Holdings' }).locator('summary').first().click();
  await page.getByText('Average cost').first().waitFor();
  await page.screenshot(shot('phone-holdings'));
  // Its chart (PH3), with an average and the RSI.
  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await page.getByRole('button', { name: 'Indicators' }).click();
  for (const name of [/^EMA 20/, /^EMA 50/, /^RSI/])
    await page.getByRole('checkbox', { name }).check();
  await page.getByRole('button', { name: 'Close' }).click();
  await page.getByRole('list', { name: /^RSI.* pane$/ }).waitFor();
  await page.waitForLoadState('networkidle');
  await page.screenshot(shot('phone-chart'));
  // Without the computer (PH4): what it read ahead, the history's tab never opened there.
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem('chartlab.phoneRead')), {
      timeout: 60_000,
    })
    .not.toBeNull();
  await page.context().setOffline(true);
  const here = page.url().replace(/#.*$/, '');
  await page.goto('about:blank');
  await page.goto(`${here}#/portfolio/holdings`);
  await page.getByText('No answer from the computer.').waitFor();
  await page.getByRole('button', { name: 'Hide amounts' }).click();
  await page.getByText('Average cost').first().waitFor({ state: 'attached' });
  await page.screenshot(shot('phone-away'));
  await page.context().setOffline(false);
  await clearLedger(page);
});

test('the changed settings', async ({ page }) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Appearance' }).click();
  await dialog.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await dialog.getByRole('combobox', { name: 'Text size' }).selectOption('1.1');
  await dialog.getByRole('tab', { name: 'General' }).click();
  await dialog.getByRole('combobox', { name: 'Messages stay' }).selectOption('10');
  await dialog.getByRole('checkbox', { name: 'Changed only' }).check();
  await dialog.screenshot(shot('settings-changed'));
});

// LP5: the Create alert dialog on a trend line that reaches past the last bar.
test('the background gallery', async ({ page }) => {
  // Settings › Appearance › Chart background: the tiles by kind (ER2), the whole gallery in view.
  await page.setViewportSize({ width: 1280, height: 1100 });
  await freshStart(page);
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await page.getByRole('tab', { name: 'Appearance' }).click();
  const gallery = page.getByRole('group', { name: 'Chart background' });
  await gallery.scrollIntoViewIfNeeded();
  await gallery.screenshot(shot('settings-backdrops'));
});

test('an alert on a drawing', async ({ page }) => {
  await clearDrawings(page);
  for (const a of (
    (await (await page.request.get('/api/alerts')).json()) as { alerts: { id: string }[] }
  ).alerts)
    await page.request.delete(`/api/alerts/${a.id}`);
  await freshStart(page);
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const end = box.width - 90;
  const at = (x: number, y: number) => [box.x + x, box.y + y] as const;
  await page.mouse.move(...at(end, 120));
  await page.mouse.down();
  await page.mouse.move(...at(end - 400, 120), { steps: 8 });
  await page.mouse.up();
  await page.keyboard.press('Alt+t');
  await page.mouse.click(...at(300, 320));
  await page.mouse.move(...at(end, 200), { steps: 4 });
  await page.mouse.click(...at(end, 200));
  await page
    .getByRole('toolbar', { name: 'Trend line toolbar' })
    .getByRole('button', { name: 'Add alert' })
    .click();
  await page
    .getByRole('dialog', { name: /^Create alert on/ })
    .getByText('The line is at')
    .waitFor();
  await page.waitForTimeout(500);
  await page.screenshot(shot('drawing-alert'));
  await page.keyboard.press('Escape');
  await clearDrawings(page);
});

// QW3's picture: an active price alert's line, its bell and its level on the axis.
test('alert line', async ({ page }) => {
  await clearDrawings(page);
  const alerts = async () =>
    ((await (await page.request.get('/api/alerts')).json()) as { alerts: { id: string }[] }).alerts;
  for (const a of await alerts()) await page.request.delete(`/api/alerts/${a.id}`);
  await page.request.post('/api/alerts', {
    data: {
      symbol: 'AAPL',
      title: 'AAPL crossing 24.5',
      rule: { kind: 'price', direction: 'crossing', level: 24.5 },
    },
  });
  await freshStart(page);
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('alert-line'));
  for (const a of await alerts()) await page.request.delete(`/api/alerts/${a.id}`);
});

// WV3's picture: three symbols picked, and an alert on each at the same distance from its price.
test('several symbols', async ({ page }) => {
  await freshStart(page);
  await page.locator('tr[data-symbol="SPY"]').click({ modifiers: ['Control'] });
  await page.locator('tr[data-symbol="NVDA"]').click({ modifiers: ['Shift'] });
  await page.getByRole('button', { name: 'Alerts…' }).click();
  await page.locator('#picked-kind').selectOption('distance');
  await page.getByRole('table', { name: 'Levels' }).getByText('340.43').waitFor();
  await page.waitForTimeout(500);
  await page.screenshot(shot('several-alerts'));
});

// WV4's picture: the watchlist on the wall, six months of each.
test('the wall', async ({ page }) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Wall', exact: true }).click();
  await expect(page.getByRole('list', { name: 'Charts: Default' }).locator('svg')).toHaveCount(6);
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('wall'));
});

test('indicators and analysis', async ({ page }) => {
  test.setTimeout(180_000);
  await chartWithIndicators(page);
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await dialog.getByRole('region', { name: 'Preview' }).waitFor();
  await page.waitForTimeout(1500);
  await dialog.screenshot(shot('indicators-dialog'));
  await page.keyboard.press('Escape');

  await measure(
    page,
    'Statistics',
    [
      [0.35, 0.3],
      [0.65, 0.3],
    ],
    true,
  );
  await page.getByRole('region', { name: 'Returns' }).waitFor();
  await page.waitForTimeout(500);
  await page.screenshot(shot('statistics'));
  await undo(page);

  await measure(page, 'Trade plan', [
    [0.45, 0.4],
    [0.6, 0.25],
    [0.6, 0.5],
  ]);
  await page
    .getByRole('region', { name: 'Headline' })
    .filter({ hasText: 'expected' })
    .waitFor({ timeout: 30_000 });
  await page.waitForTimeout(500);
  await page.screenshot(shot('trade-plan'));
  await page.getByRole('tab', { name: 'History' }).click();
  await page.getByRole('button', { name: 'Run' }).click();
  await page
    .getByRole('region', { name: 'Headline' })
    .filter({ hasText: 'firings that hit a side' })
    .waitFor({ timeout: 60_000 });
  await page.waitForTimeout(500);
  await page.screenshot(shot('setup-history'));
  await page.getByRole('tab', { name: 'Check' }).click();
  await page.getByRole('table', { name: 'Sizing limits' }).waitFor({ timeout: 30_000 });
  await page.waitForTimeout(500);
  await page.screenshot(shot('size-check'));
  await page.getByRole('tab', { name: 'Odds' }).click();
  const odds = page.getByRole('tabpanel', { name: 'Odds' });
  await odds.getByRole('button', { name: 'Run' }).click();
  await odds.getByRole('table', { name: 'Odds ranges' }).waitFor({ timeout: 120_000 });
  await page.waitForTimeout(500);
  await page.screenshot(shot('odds'));
  await page.getByRole('tab', { name: 'Check' }).click();
  const size = page.getByRole('tabpanel', { name: 'Check' });
  await size.getByLabel(/Your P\(target before stop\)/).fill('60');
  await size.getByRole('button', { name: 'Record as skipped' }).click();
  await size.getByRole('status').filter({ hasText: 'Recorded as skipped' }).waitFor();
  await page.getByRole('tab', { name: 'Journal' }).click();
  await page
    .getByRole('tabpanel', { name: 'Journal' })
    .getByRole('table', { name: 'Brier scores' })
    .waitFor({ timeout: 30_000 });
  await page.waitForTimeout(500);
  await page.screenshot(shot('journal'));
  await page.getByRole('tab', { name: 'Plan' }).click();
  await undo(page);

  const sidebar = page.getByRole('complementary', { name: 'Watchlist and details' });
  await openTab(page, 'Risk');
  await openDetails(page);
  await page.waitForTimeout(500);
  await sidebar.screenshot(shot('risk'));
});

test("the journal's lessons", async ({ page }) => {
  await stubLessons(page);
  await freshStart(page);
  await page.getByRole('button', { name: 'Show trade plan' }).click();
  await page.getByRole('tab', { name: 'Journal' }).click();
  const lessons = page.getByRole('region', { name: 'Lessons' });
  await lessons.getByRole('table', { name: 'Paper trades by strategy' }).waitFor();
  await page.evaluate(() => {
    document.querySelector('[aria-label="Lessons"]')?.scrollIntoView({ block: 'start' });
  });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('journal-lessons'));
});

test('data', async ({ page }) => {
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await openTab(page, 'Data quality');
  const sidebar = page.getByRole('complementary', { name: 'Watchlist and details' });
  await sidebar.getByRole('region', { name: 'Backfill', exact: true }).waitFor();
  await page.mouse.move(0, 0); // the rail button's tooltip would cover the table
  await page.waitForTimeout(1000);
  await sidebar.screenshot(shot('data-quality'));
  // The heading, the status line and the table: the note under it runs into the bottom bar.
  const region = sidebar.getByRole('region', { name: 'Backfill', exact: true });
  const box = await region.boundingBox();
  const table = await region.getByRole('table').boundingBox();
  if (box === null || table === null) throw new Error('no backfill table');
  await page.screenshot({
    ...shot('backfill'),
    clip: { ...box, height: table.y + table.height - box.y + 8 },
  });
});

test('strategies', async ({ page }) => {
  test.setTimeout(180_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const panel = page.getByRole('region', { name: 'Results panel' });
  await panel.getByRole('tab', { name: 'Overview' }).waitFor({ timeout: 60_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('strategy-backtest'));

  await tab
    .getByRole('navigation', { name: 'Strategy sections' })
    .getByRole('button', { name: 'Evaluate' })
    .click();
  await tab
    .getByRole('region', { name: 'Evaluate', exact: true })
    .getByRole('button', { name: 'Walk-forward' })
    .click();
  await panel.getByRole('table', { name: 'Windows' }).waitFor({ timeout: 90_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('strategy-evaluate'));

  await tab
    .getByRole('region', { name: 'Across the watchlist' })
    .getByRole('button', { name: 'Run on watchlist' })
    .click();
  await panel.getByRole('table', { name: 'Symbols' }).waitFor({ timeout: 90_000 });
  await panel.getByRole('tab', { name: 'Sectors' }).click();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('watchlist-sectors'));
});

test('leaderboard', async ({ page }) => {
  test.setTimeout(240_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page.getByRole('button', { name: 'Show strategy' }).click();
  await page
    .getByRole('navigation', { name: 'Strategy sections' })
    .getByRole('button', { name: 'Leaderboard' })
    .click();
  const board = page.getByRole('region', { name: 'Leaderboard', exact: true });
  await board.getByRole('radio', { name: 'Long-term' }).click();
  await board.getByRole('textbox', { name: 'Symbols' }).fill('AAPL, NVDA');
  await board.getByLabel('In sample, years').fill('5');
  await board.getByLabel('Out of sample, years').fill('2');
  await board.getByLabel('Out of sample, years').blur();
  await board.getByRole('button', { name: 'Run' }).click();
  await board.getByText('is seen only by the chosen model').waitFor({ timeout: 180_000 });
  await board.getByRole('table', { name: 'Leaderboard rows' }).scrollIntoViewIfNeeded();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page
    .getByRole('complementary', { name: 'Watchlist and details' })
    .screenshot(shot('leaderboard'));

  // The Portfolio board (BT2) and a row's robustness check (BT3).
  await board.getByRole('radio', { name: 'Portfolio' }).click();
  await board.getByRole('textbox', { name: 'Symbols' }).fill('SPY, XLK, XLF, JPM');
  await board.getByLabel('In sample, years').fill('1');
  await board.getByLabel('Out of sample, years').fill('0.5');
  await board.getByLabel('Out of sample, years').blur();
  await board.getByRole('button', { name: 'Run', exact: true }).click();
  await board.getByText('is seen only by the chosen model').waitFor({ timeout: 120_000 });
  const panel = page.getByRole('complementary', { name: 'Watchlist and details' });
  await board.getByRole('table', { name: 'Portfolio rows' }).evaluate((table) => {
    table.scrollIntoView({ block: 'start' });
  });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await panel.screenshot(shot('leaderboard-portfolio'));
  await board.getByRole('button', { name: 'Check robustness' }).click();
  const robust = board.getByRole('table', { name: /^Robustness of / });
  await robust.waitFor({ timeout: 120_000 });
  await robust.scrollIntoViewIfNeeded();
  await page.mouse.move(0, 0);
  await panel.screenshot(shot('leaderboard-robustness'));

  // The row's paper account (BT4), started in October 2026, and every bot by its stage.
  try {
    await pastTrendAccount(page.request);
    await page
      .getByRole('navigation', { name: 'Views' })
      .getByRole('button', { name: 'Agents' })
      .click();
    const view = page.getByRole('region', { name: 'Agents', exact: true });
    await view.getByRole('tab', { name: 'Accounts' }).click();
    await view.getByRole('button', { name: /^Portfolio / }).click();
    const account = view.getByRole('region', { name: 'Trend portfolio, Fixed' });
    const assets = account.getByRole('table', { name: 'Assets of the account' });
    await assets.waitFor({ timeout: 60_000 });
    await assets.scrollIntoViewIfNeeded();
    await page.mouse.move(0, 0);
    await page.waitForTimeout(1500);
    await page.screenshot(shot('agents-trend'));
    await view.getByRole('tab', { name: 'Home' }).click();
    await view.getByRole('table', { name: 'Paper accounts' }).locator('polyline').waitFor();
    await page.mouse.move(0, 0);
    await page.screenshot(shot('agents-home'));
  } finally {
    await removeModel(page.request, null);
  }
});

test('markets and research', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  const views = page.getByRole('navigation', { name: 'Views' });
  await views.getByRole('button', { name: 'Markets' }).click();
  const markets = page.getByRole('region', { name: 'Markets', exact: true });
  await markets.getByRole('table', { name: 'Breadth by market' }).waitFor({ timeout: 30_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('markets'));
  const history = markets.getByRole('region', { name: 'Israel over time' });
  await history.getByRole('img', { name: /^Real rate: / }).waitFor();
  await history.screenshot(shot('markets-israel-over-time'));

  await views.getByRole('button', { name: 'Sectors' }).click();
  const research = page.getByRole('region', { name: 'Sectors', exact: true });
  await research.getByRole('tab', { name: 'Rotation' }).click();
  await research.getByRole('table', { name: 'Rotation by symbol' }).waitFor({ timeout: 30_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('research-rotation'));
  // Residuals (QB1): one stock's s-score and cumulative residual over the table.
  await research.getByRole('tab', { name: 'Residuals' }).click();
  const residuals = research.getByRole('table', { name: 'Residuals by stock' });
  await residuals.getByRole('button', { name: 'JPM' }).click({ timeout: 30_000 });
  await research.getByRole('img', { name: /^JPM's s-score/ }).waitFor();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('research-residuals'));
  // Portfolio (QB2a): the frontier and the six portfolios against 1/N.
  await research.getByRole('tab', { name: 'Portfolio' }).click();
  await research
    .getByRole('table', { name: 'Portfolios against 1/N', exact: true })
    .waitFor({ timeout: 30_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('research-portfolio'));
  // ETF lab (QB2b): SPY against the sector ETFs' portfolios, net of costs.
  await research.getByRole('tab', { name: 'ETF lab' }).click();
  await research
    .getByRole('table', { name: 'SPY against the portfolios of its members' })
    .waitFor({ timeout: 30_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('research-etf-lab'));
  // Relations (QB5): a run on the four stocks, the tree, the clusters and the breaks.
  await research.getByRole('tab', { name: 'Relations' }).click();
  const recompute = research.getByRole('button', { name: 'Recompute', exact: true });
  await recompute.click();
  await expect(recompute).toBeEnabled({ timeout: 120_000 });
  await research.getByRole('img', { name: /minimum spanning tree/ }).waitFor();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('research-relations'));
  // Events (NT5): Mondays on AAPL, each horizon and the average path.
  await research.getByRole('tab', { name: 'Events' }).click();
  await research.getByRole('textbox', { name: 'Title' }).fill('Mondays');
  await research.getByRole('textbox', { name: 'Symbols' }).fill('AAPL');
  await research.getByRole('checkbox', { name: 'Mon', exact: true }).check();
  await research.getByRole('button', { name: 'Run the study' }).click();
  await research.getByRole('img', { name: /average net path/ }).waitFor({ timeout: 120_000 });
  await research.getByRole('table', { name: 'Each horizon' }).scrollIntoViewIfNeeded();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('research-events'));
  // Agents › Research agent (NT7): a run on the trading universe, its facts and the finalists' gates.
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Agents' })
    .click();
  const agents = page.getByRole('region', { name: 'Agents', exact: true });
  await agents.getByRole('tab', { name: 'Research agent' }).click();
  const candidates = agents.getByRole('spinbutton', { name: 'Candidates' });
  await candidates.fill('300');
  await candidates.press('Enter');
  const agentRun = agents.getByRole('button', { name: 'Run the agent' });
  await agentRun.click();
  await expect(agents.getByLabel('The run')).toContainText('300 in this run', {
    timeout: 120_000,
  });
  await expect(agentRun).toBeEnabled();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('agents-research'));
});

test('planner', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  await planner.getByLabel('Value path', { exact: true }).selectOption('historical');
  await planner.getByLabel('Bank of Israel rate', { exact: true }).selectOption('historical');
  await planner.getByRole('tab', { name: 'Compare' }).click();
  await planner.getByRole('button', { name: 'Compare', exact: true }).click();
  await planner
    .getByRole('button', { name: 'Download CSV: net worth' })
    .waitFor({ timeout: 60_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('planner-compare'));

  // A rate and inflation scenario: +3 points from the third year, beside the plan without it.
  await planner.getByRole('tab', { name: 'Market' }).click();
  const market = planner.getByRole('tabpanel', { name: 'Market' });
  await market.getByLabel('Use a rate path').check();
  await expect(market.getByLabel('Step 1 rate %')).toHaveValue('0.25');
  await market.getByRole('button', { name: 'Add a step' }).click();
  await market.getByLabel('Step 2 from month').fill('24');
  await market.getByLabel('Step 2 rate %').fill('3.25');
  await market.getByLabel('Step 2 inflation %').fill('5');
  await market
    .getByRole('group', { name: 'Inflation' })
    .screenshot(shot('planner-rate-scenario-form'));
  await planner.getByRole('tab', { name: 'Compare' }).click();
  await planner.getByRole('button', { name: 'Compare', exact: true }).click();
  const effect = planner.getByRole('region', {
    name: 'With and without the rate path',
    exact: true,
  });
  await effect
    .getByRole('img', { name: /^CPI, 100 on the first day/ })
    .waitFor({ timeout: 60_000 });
  await page.mouse.move(0, 0);
  await effect.screenshot(shot('planner-rate-scenario'));
});

test('planner: what reaches a goal', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 1000 });
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner', exact: true })
    .click();
  const market = page
    .getByRole('region', { name: 'Planner', exact: true })
    .getByRole('tabpanel', { name: 'Market' });
  await market.getByLabel('Ticker 1').fill('aapl');
  await market.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await market.getByRole('button', { name: 'Run', exact: true }).click();
  await market.getByLabel('Goal ₪ net, real').fill('400000');
  await market.getByRole('button', { name: 'Find what reaches it' }).click();
  const note = market.getByText(/Each card changes one thing/);
  await note.waitFor({ timeout: 60_000 });
  const heading = market.getByRole('heading', { name: 'Reaching a goal' });
  await heading.evaluate((e) => {
    e.scrollIntoView({ block: 'start' });
  });
  const top = await heading.boundingBox();
  const bottom = await note.boundingBox();
  if (top === null || bottom === null) throw new Error('no goal on screen');
  await page.screenshot({
    ...shot('planner-market-goal'),
    clip: {
      x: top.x - 12,
      y: top.y - 12,
      width: 820,
      height: bottom.y + bottom.height - top.y + 24,
    },
  });
});

test('planner: where the end value comes from, the map and the fan', async ({ page }) => {
  test.setTimeout(180_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByRole('tab', { name: 'Apartment' }).click();
  await planner.getByLabel('Value path', { exact: true }).selectOption('historical');
  await planner.getByLabel('Bank of Israel rate', { exact: true }).selectOption('historical');
  await planner.getByRole('tab', { name: 'Compare' }).click();
  await planner.getByRole('button', { name: 'Compare', exact: true }).click();
  await planner.getByRole('button', { name: 'Draw the breakeven map' }).click();
  const map = planner.getByRole('img', { name: /^Breakeven map/ });
  await map.waitFor({ timeout: 120_000 });
  // The heading, the selects and the waterfall, on a page tall enough for them.
  await page.setViewportSize({ width: 1280, height: 1400 });
  const title = planner.getByRole('heading', { name: 'Where the end value comes from' });
  await title.evaluate((element) => {
    element.scrollIntoView({ block: 'start' });
  });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  const from = await title.boundingBox();
  const bars = await planner
    .getByRole('img', { name: /^From the money put in to the end value/ })
    .boundingBox();
  if (from === null || bars === null) throw new Error('no waterfall on screen');
  await page.screenshot({
    ...shot('planner-compare-waterfall'),
    clip: {
      x: bars.x - 8,
      y: from.y - 8,
      width: bars.width + 16,
      height: bars.y + bars.height - from.y + 40,
    },
  });

  // CR2: the constant rates, from the heading to the end of the parts.
  await page.setViewportSize({ width: 1280, height: 1500 });
  const constant = planner.getByRole('heading', { name: 'At constant rates' });
  await planner.getByLabel('Difference against').waitFor({ timeout: 60_000 });
  await constant.evaluate((element) => {
    element.scrollIntoView({ block: 'start' });
  });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  const rates = await constant.boundingBox();
  const parts = await planner
    .getByRole('img', { name: /^What adds up to .+, at constant rates$/ })
    .boundingBox();
  if (rates === null || parts === null) throw new Error('no constant rates on screen');
  await page.screenshot({
    ...shot('planner-compare-constant'),
    clip: {
      x: parts.x - 8,
      y: rates.y - 8,
      width: parts.width + 16,
      height: parts.y + parts.height - rates.y + 16,
    },
  });

  await planner.getByRole('button', { name: 'Run history', exact: true }).click();
  const fan = planner.getByRole('img', { name: /^Net worth by month, real/ });
  await fan.waitFor({ timeout: 120_000 });
  // The heading, the fan and the odds under it, on a page tall enough for the three.
  await page.setViewportSize({ width: 1280, height: 1400 });
  const heading = planner.getByRole('heading', { name: 'Net worth by month', exact: true });
  await heading.evaluate((element) => {
    element.scrollIntoView({ block: 'start' });
  });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  const top = await heading.boundingBox();
  const odds = await planner.getByRole('img', { name: /^P\(.+\) by month/ }).boundingBox();
  if (top === null || odds === null) throw new Error('no fan on screen');
  await page.screenshot({
    ...shot('planner-compare-fan'),
    clip: {
      x: odds.x - 8,
      y: top.y - 8,
      width: odds.width + 16,
      height: odds.y + odds.height - top.y + 48,
    },
  });
});

test('planner: equity', async ({ page }) => {
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
  await equity.getByRole('combobox', { name: 'Tax year' }).selectOption('2026');
  await equity.getByLabel('Gross salary ₪ a month').fill('25000');
  await equity.getByText(/income tax/).waitFor();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('planner-equity'));
});

test('planner: the ESPP plan', async ({ page }) => {
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
  await equity.getByLabel('Gross salary ₪ a month').fill('40000');
  await equity.getByRole('combobox', { name: 'First offering year' }).selectOption('2021');
  const results = equity.getByRole('group', { name: 'ESPP results' });
  await results.getByRole('table', { name: 'Sale rules compared' }).waitFor();
  // Taller than the results, so the sticky header never covers them.
  await page.setViewportSize({ width: 1280, height: 2400 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await results.screenshot(shot('planner-equity-espp'));
});

test('planner: the RSU plan', async ({ page }) => {
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  await equity.getByRole('combobox', { name: 'RSU stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'RSU stock' }).press('Enter');
  await equity.getByLabel('Gross salary ₪ a month').fill('40000');
  await equity.getByRole('tab', { name: 'RSU' }).click();
  await equity.getByRole('combobox', { name: 'First grant year' }).selectOption('2021');
  const results = equity.getByRole('group', { name: 'RSU results' });
  await results.getByRole('table', { name: 'Sale rules compared' }).waitFor();
  // Taller than the results, so the sticky header never covers them.
  await page.setViewportSize({ width: 1280, height: 2400 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await results.screenshot(shot('planner-equity-rsu'));
});

test('planner: the Equity tab in the Market plan', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
  await equity.getByLabel('Gross salary ₪ a month').fill('40000');
  await equity.getByRole('combobox', { name: 'First offering year' }).selectOption('2022');
  await planner.getByRole('tab', { name: 'Market' }).click();
  const market = planner.getByRole('tabpanel', { name: 'Market' });
  await market.getByLabel('Ticker 1').fill('aapl');
  await market.getByRole('checkbox', { name: 'Add the Equity tab’s sales as deposits' }).check();
  await market.getByRole('button', { name: 'Run', exact: true }).click();
  const table = market.getByRole('table', { name: 'Deposits from the Equity tab' });
  await table.waitFor({ timeout: 60_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await table.screenshot(shot('planner-market-equity'));
});

test('planner: repay the mortgage, or invest', async ({ page }) => {
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Mortgage' }).click();
  const tab = planner.getByRole('tabpanel', { name: 'Mortgage' });
  await tab.getByRole('button', { name: 'Run', exact: true }).click();
  await tab.getByRole('table', { name: 'The three ways' }).waitFor();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('planner-mortgage'));
});

test('planner: the repayment from every start in history', async ({ page }) => {
  await freshStart(page);
  await page.goto('/#/planner/mortgage');
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  const market = planner.getByRole('tabpanel', { name: 'Market' });
  const tab = planner.getByRole('tabpanel', { name: 'Mortgage' });
  const history = tab.getByRole('region', { name: 'Every start in history' });
  await tab.getByRole('button', { name: 'Run', exact: true }).click();
  await history.getByRole('button', { name: 'Change the mix' }).click();
  await market.getByLabel('Ticker 1').fill('aapl');
  await market.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Mortgage' }).click();
  await history.getByRole('button', { name: 'Run every start' }).click();
  await history.getByLabel('Loans of').selectOption('10 years', { timeout: 60_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await history.locator('figure').screenshot(shot('planner-mortgage-history'));
});

test('planner: refinance the mortgage', async ({ page }) => {
  await freshStart(page);
  await page.goto('/#/planner/mortgage');
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  const tab = planner.getByRole('tabpanel', { name: 'Mortgage' });
  await tab.getByRole('radio', { name: 'Refinance' }).click();
  // Prime stays: the test data's Bank of Israel rate is far from the one its average is of.
  await tab.getByLabel('Refinance Track 2: prime').uncheck();
  await tab.getByLabel('Track 1 new rate', { exact: true }).selectOption('Typed');
  await tab.getByLabel('Track 1 new rate %').fill('4.2');
  await tab.getByRole('button', { name: 'Run', exact: true }).click();
  await tab.getByRole('table', { name: 'Track by track' }).waitFor();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('planner-mortgage-refinance'));
  const history = tab.getByRole('region', { name: 'Every month in history' });
  await history.getByRole('button', { name: 'Run every month' }).click();
  await history.locator('figure').waitFor({ timeout: 60_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await history.locator('figure').screenshot(shot('planner-mortgage-refinance-history'));
});

test('planner: the best route in hindsight', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Hindsight' }).click();
  const tab = planner.getByRole('tabpanel', { name: 'Hindsight' });
  await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
  await tab.getByLabel('Deposit amount 1').fill('50000');
  await tab.getByLabel('Tickers to add').fill('AAPL, MSFT, TEVA.TA');
  await tab.getByLabel('Tickers to add').press('Enter');
  await tab.getByRole('button', { name: 'Run', exact: true }).click();
  await tab.getByText(/^Exact: no other plan/).waitFor({ timeout: 60_000 });
  await tab.locator('summary').filter({ hasText: 'Assumptions' }).click();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('planner-hindsight'));
  // The money over time, two holdings and cash, beside the S&P 500 (MX3b).
  const graph = tab
    .locator('figure')
    .filter({ has: page.getByRole('img', { name: /^My money over time/ }) });
  await graph.getByLabel('S&P 500').check();
  await page.mouse.move(0, 0);
  await graph.screenshot(shot('planner-hindsight-graph'));
  // What each thing known in advance added (MX5).
  await tab.getByRole('button', { name: 'Show the ladder' }).click();
  const ladder = tab.getByRole('region', { name: 'What knowing the future was worth' }).first();
  await ladder.getByRole('table').waitFor({ timeout: 60_000 });
  await page.mouse.move(0, 0);
  await ladder.screenshot(shot('planner-hindsight-ladder'));
  // The same plan from other years and for other lengths (MX6).
  await tab.getByRole('button', { name: 'Draw the map' }).click();
  const map = tab.getByRole('region', { name: 'Other periods: a map' }).first();
  await map.getByRole('table').waitFor({ timeout: 90_000 });
  await page.mouse.move(0, 0);
  await map.screenshot(shot('planner-hindsight-map'));
  // What was there for somebody who knew nothing (MX7): the ways and the random routes.
  await tab.getByRole('button', { name: 'Run the ways that know nothing' }).click();
  const known = tab.getByRole('region', { name: 'Could it have been known' }).first();
  const routes = known.locator('figure').first();
  await routes.waitFor({ timeout: 60_000 });
  await page.setViewportSize({ width: 1280, height: 1400 });
  await page.mouse.move(0, 0);
  const [top, bottom] = [await known.boundingBox(), await routes.boundingBox()];
  if (top === null || bottom === null) throw new Error('The ways are not on screen');
  await page.screenshot({
    ...shot('planner-hindsight-known'),
    clip: { ...top, height: bottom.y + bottom.height - top.y },
  });
  await page.setViewportSize({ width: 1280, height: 800 });
  // The same deposits in a study fund first (MX9).
  const fund = tab.getByRole('region', { name: 'With a study fund' }).first();
  await fund.getByRole('button', { name: 'Compare with a study fund' }).click();
  await fund.locator('figure').first().waitFor({ timeout: 60_000 });
  await page.setViewportSize({ width: 1280, height: 1400 });
  await page.mouse.move(0, 0);
  await fund.screenshot(shot('planner-hindsight-fund'));
  await page.setViewportSize({ width: 1280, height: 800 });
  // A range, and what does not go with it (MX4).
  await tab.locator('summary').filter({ hasText: 'Limits' }).click();
  const limits = tab.locator('details').filter({ has: page.getByLabel('How the money is split') });
  await limits.getByLabel('How the money is split').selectOption('Each stock within a range');
  await limits.getByText('A range of its own for a stock').click();
  await limits.getByLabel('AAPL at least %').fill('20');
  await limits.getByLabel('AAPL at least %').blur();
  await page.mouse.move(0, 0);
  await page.setViewportSize({ width: 1280, height: 1400 });
  await limits.scrollIntoViewIfNeeded();
  await limits.screenshot(shot('planner-hindsight-limits'));
});

test('planner: the equity worlds', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  await equity.getByRole('combobox', { name: 'ESPP stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'ESPP stock' }).press('Enter');
  await equity.getByRole('combobox', { name: 'RSU stock' }).fill('AAPL');
  await equity.getByRole('combobox', { name: 'RSU stock' }).press('Enter');
  await equity.getByLabel('Gross salary ₪ a month').fill('40000');
  await equity.getByRole('tab', { name: 'Worlds' }).click();
  const worlds = equity.getByRole('group', { name: 'Hold or diversify' });
  await worlds.getByLabel('Years from the plans’ start').fill('8');
  await worlds.getByLabel('Worlds', { exact: true }).fill('200');
  await worlds.getByRole('button', { name: 'Run the worlds' }).click();
  await worlds
    .getByRole('heading', { name: /Simulation: 200 worlds/ })
    .waitFor({ timeout: 90_000 });
  // Taller than the results, so the sticky header never covers them.
  await page.setViewportSize({ width: 1280, height: 3200 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await worlds.screenshot(shot('planner-equity-worlds'));
});

test('planner: both phases', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByLabel('Compare with a study fund and a provident fund').check();
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  await withdraw.getByLabel('The account is').selectOption('plan');
  await withdraw.getByLabel('Run the deposit years in every realization').check();
  await withdraw.getByLabel('Years', { exact: true }).fill('10');
  await withdraw.getByLabel('Amount ₪ a month, net').fill('2000');
  await withdraw.locator('summary', { hasText: 'History and simulated worlds' }).click();
  await withdraw.getByLabel('Worlds', { exact: true }).fill('100');
  await withdraw.getByRole('button', { name: 'Simulate' }).click();
  const heading = withdraw.getByRole('heading', { name: /both phases$/ });
  await heading.waitFor({ timeout: 60_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await heading.scrollIntoViewIfNeeded();
  await page.screenshot(shot('planner-retirement'));
});

test('planner: a tracked plan', async ({ page }) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  await withdraw.getByLabel('Starts on', { exact: true }).fill('15/01/2010');
  await withdraw.getByLabel('Starts on', { exact: true }).blur();
  await withdraw.getByLabel('Amount ₪ a month, net').fill('6000');
  await withdraw.getByRole('button', { name: 'Track this plan' }).click();
  const naming = page.getByRole('dialog', { name: 'Track this plan' });
  await naming.getByRole('textbox', { name: 'Name' }).fill('Retirement');
  await naming.getByRole('button', { name: 'Track plan' }).click();
  const track = planner.getByRole('tabpanel', { name: 'Track' });
  for (const [month, balance] of [
    ['12', '1040000'],
    ['24', '1010000'],
  ] as const) {
    await track.getByRole('spinbutton', { name: 'Month' }).fill(month);
    await track.getByRole('spinbutton', { name: 'Balance ₪' }).fill(balance);
    await track.getByRole('button', { name: 'Save balance' }).click();
    await expect(track.getByText(new RegExp(`month ${month} of \\d+, the balance`))).toBeVisible({
      timeout: 60_000,
    });
  }
  await expect(page.getByText(/^Tracking Retirement/)).toBeHidden({ timeout: 15_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(1000);
  await page.screenshot(shot('planner-track'));
  await track.getByRole('button', { name: 'Delete plan' }).click();
  await page.getByRole('button', { name: 'Delete Retirement' }).click();
});

/** A Long-term account as if started on 3 Jan 2005 at that day's Bank of Israel rate, run to the
 *  end of the E2E data, so that it has a curve (a started account begins at the next session). */
async function pastAccount(page: Page, model: string) {
  const board = (await (await page.request.get('/api/leaderboard/long_term')).json()) as {
    defaults: { settings: Record<string, unknown> };
  };
  const rate = 4.308; // 31 Dec 2004, backend/fixtures/macro/usd_ils_boi.csv
  const definition = {
    profile: 'long_term',
    strategies: [{ strategy: model, symbols: SYMBOLS }],
    settings: { ...board.defaults.settings, capital: 100_000 / rate },
    start: '2005-01-03',
    mode: 'forward',
    account: { capital: 100_000, rate, rate_day: '2004-12-31' },
    // The Long-term defaults (accounts.LIMITS, ADR 0094): its Risk card shows.
    limits: { max_exposure_pct: 100, max_symbol_pct: 30, max_positions: 12, kill_drawdown_pct: 25 },
  };
  const made = await page.request.post('/api/agents', {
    data: { name: 'Long-term account', definition },
  });
  if (!made.ok()) throw new Error(await made.text());
  const { id } = (await made.json()) as { id: string };
  const ran = await page.request.post(`/api/agents/${id}/run`, { data: { cursor: null } });
  if (!ran.ok()) throw new Error(await ran.text());
}

test('agents', async ({ page }) => {
  test.setTimeout(400_000);
  let name: string | null = null;
  try {
    name = await saveEdgeModel(page.request);
    await freshStart(page);
    await page
      .getByRole('navigation', { name: 'Views' })
      .getByRole('button', { name: 'Agents' })
      .click();
    const view = page.getByRole('region', { name: 'Agents', exact: true });
    await view.getByRole('tab', { name: 'Recommendations' }).click();
    await view
      .getByRole('radiogroup', { name: 'Profile' })
      .getByRole('radio', { name: 'Long-term' })
      .click();
    await view.getByRole('article').waitFor({ timeout: 60_000 });
    // The meta-label filter under the board of now (AG6): walked once, then its card.
    const filter = view.getByRole('region', { name: 'Meta-label filter' });
    await filter.getByText(/^The newest /).waitFor({ timeout: 120_000 });
    await page.setViewportSize({ width: 1280, height: 2600 }); // the whole card, unscrolled
    await page.mouse.move(0, 0);
    await page.waitForTimeout(500);
    await filter.screenshot(shot('agents-filter'));
    await page.setViewportSize({ width: 1280, height: 800 });
    await view.getByLabel('As of', { exact: true }).fill('30/06/2005');
    await view.getByLabel('As of', { exact: true }).press('Enter');
    await view.getByText('as of 30/06/2005').waitFor({ timeout: 60_000 });
    const tickets = view.getByRole('list', { name: 'Recommendations' }).getByRole('button');
    const acting = tickets.filter({ hasNotText: /Hold EV/ });
    await ((await acting.count()) > 0 ? acting : tickets).first().click();
    await page.mouse.move(0, 0);
    await page.waitForTimeout(1000);
    await page.screenshot(shot('agents-recommendations'));

    await view.getByRole('tab', { name: 'Paper agents' }).click();
    await view.getByRole('button', { name: 'New paper agent', exact: true }).click();
    const panel = view.getByRole('complementary', { name: 'New paper agent' });
    await panel.getByLabel('Name').fill('Replay 2005-2006');
    await panel.getByLabel('Model').selectOption(name);
    await panel.getByLabel('Start', { exact: true }).fill('03/01/2005');
    await panel.getByLabel('Start', { exact: true }).press('Enter');
    await panel.getByLabel('End', { exact: true }).fill('29/12/2006');
    await panel.getByLabel('End', { exact: true }).press('Enter');
    await panel.getByRole('button', { name: 'Create the agent', exact: true }).click();
    const agent = view.getByRole('region', { name: 'Replay 2005-2006' });
    await agent.getByRole('button', { name: 'Run to the last closed bar', exact: true }).click();
    await agent.getByText('Since start').waitFor({ timeout: 60_000 });
    await page.mouse.move(0, 0);
    await page.waitForTimeout(1000);
    await page.screenshot(shot('agents-paper'));

    await view.getByRole('tab', { name: 'Accounts' }).click();
    const accounts = view.getByRole('tabpanel', { name: 'Accounts' });
    await accounts.getByRole('button', { name: /^Long-term/ }).click();
    await accounts.getByRole('button', { name: 'Start an account', exact: true }).click();
    const start = view.getByRole('complementary', { name: 'Start the Long-term account' });
    await start.getByLabel('Model').waitFor();
    await page.waitForTimeout(500);
    await page.screenshot(shot('agents-start'));
    await start.getByRole('button', { name: 'Cancel', exact: true }).click();

    await pastAccount(page, name);
    await reload(page);
    await page
      .getByRole('navigation', { name: 'Views' })
      .getByRole('button', { name: 'Agents' })
      .click();
    await view.getByRole('tab', { name: 'Accounts' }).click();
    await accounts.getByRole('button', { name: /^Long-term/ }).click();
    const account = view.getByRole('region', { name: 'Long-term account' });
    await account.getByText('Trading', { exact: true }).waitFor({ timeout: 60_000 });
    await account.getByRole('region', { name: 'Risk' }).waitFor();
    await page.mouse.move(0, 0);
    await page.waitForTimeout(1500);
    await page.screenshot(shot('agents-account'));
  } finally {
    await removeModel(page.request, name);
  }
});

test('agents: ranking', async ({ page }) => {
  test.setTimeout(240_000);
  await freshStart(page);
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Agents' })
    .click();
  const view = page.getByRole('region', { name: 'Agents', exact: true });
  await view.getByRole('tab', { name: 'Ranking' }).click();
  const recompute = view.getByRole('button', { name: 'Recompute', exact: true });
  await recompute.click();
  await expect(recompute).toBeEnabled({ timeout: 180_000 });
  await view
    .getByText(/^Not tested: /)
    .first()
    .waitFor();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('agents-ranking'));
});

// Last: it loads the 5m bars, which Data quality then lists.
test('desk', async ({ page }) => {
  await clearDrawings(page);
  await freshStart(page);
  const steps = await drawnDesk(page);
  const trigger = steps.getByRole('button', { name: /^Trigger/ });
  await trigger.click();
  await page.getByText(/^Drawn on 5m/).waitFor({ state: 'hidden', timeout: 15_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(800);
  await page.screenshot(shot('desk'));
  // The plan's three alerts in one go (DT7), from the desk's Alerts step.
  const alerts = steps.getByRole('button', { name: /^Alerts from the plan/ });
  await alerts.click();
  await steps.getByRole('button', { name: 'Alert my plan' }).click();
  await steps.getByText('The stop and the target are armed').waitFor({ timeout: 15_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('alert-my-plan'));
  await page.getByText(/^Alerts set for/).waitFor({ state: 'hidden', timeout: 30_000 });
  // The Scan tab on the same scan (DT6).
  await openTab(page, 'Scan');
  await page.getByRole('region', { name: 'Scan results' }).waitFor();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('scan'));
  // The News tab before the trade (DT8): tags, New, the day's move and the earnings date.
  await page.getByRole('button', { name: 'Show news' }).click();
  await page.getByRole('region', { name: 'Headline', exact: true }).waitFor({ timeout: 30_000 });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('news'));
  await clearDrawings(page);
});

// DC1: the demo centre's window beside the screen it is about, on e2e/data/handoff.md.
test('the demo steps', async ({ page }) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  await page.getByRole('button', { name: 'Demo steps' }).click();
  const demo = page.getByRole('region', { name: 'Demo steps' });
  await demo.getByText('With a last day').click();
  await demo.getByText('Phase ER').click();
  await demo.getByRole('button', { name: 'Passed' }).last().click();
  await expect(demo).toContainText('1 of 3 marked');
  await page.mouse.move(0, 0);
  await page.screenshot(shot('demo-steps'));
});

test('the notification centre', async ({ page }) => {
  // UT4: the centre's kinds, answered here (the offline backend fires nothing).
  const at = Math.floor(Date.now() / 1000);
  const message = (id: number, ago: number, kind: string, title: string, extra = {}) => ({
    id, created: at - ago, kind, title, body: '', link: null, read: id < 3, ...extra }); // prettier-ignore
  const messages = [
    message(5, 60, 'watcher', 'Moving averages lined up: SMA 20 231.40 > SMA 50 228.10', {
      link: { symbol: 'AAPL' },
    }),
    message(4, 900, 'follow_up', 'AAPL, Moving averages lined up: day 1', {
      body: 'entry 121.00; now 121.50, +0.41% gross',
      link: { symbol: 'AAPL', tab: 'alerts' },
    }),
    message(3, 3600, 'account', 'Swing: bought 12 MSFT at the open', { link: { view: 'agents' } }),
    message(2, 7200, 'app', 'Could not save the layout', { link: { view: 'chart' } }),
    message(1, 86_400, 'alert', 'SPY crossed 600.00', { link: { symbol: 'SPY' } }),
  ];
  await page.route('**/api/inbox', (route) => route.fulfill({ json: { messages, unread: 3 } }));
  await freshStart(page);
  await page.getByRole('button', { name: 'Notifications, 3 unread' }).click();
  await page.getByRole('dialog', { name: 'Notifications' }).getByRole('listitem').first().waitFor();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(500);
  await page.screenshot(shot('notification-centre'));
});
