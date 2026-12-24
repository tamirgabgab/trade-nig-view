import { expect, test, type Locator, type Page } from '@playwright/test';

import { claudeOn, freshStart, openLearnPage, reload } from './fixtures.ts';

/** A section of the Strategy tab, unfolded from its anchor (UX8: Evaluate, Leaderboard and Ideas
 *  are folded at first). */
async function section(tab: Locator, name: string): Promise<Locator> {
  await tab
    .getByRole('navigation', { name: 'Strategy sections' })
    .getByRole('button', { name })
    .click();
  return tab.getByRole('region', { name, exact: true });
}

/** The backtest's numbers: in the results panel only (UX8), on its Performance tab. */
async function performance(page: Page): Promise<Locator> {
  const panel = page.getByRole('region', { name: 'Results panel' });
  await panel.getByRole('tab', { name: 'Performance' }).click({ timeout: 30_000 });
  return panel.getByRole('table', { name: 'Performance' });
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('Strategy tab: a profile, an example and a Python file, their signals, save and reload', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await expect(
    tab
      .getByRole('radiogroup', { name: 'Trader profile' })
      .getByRole('radio', { name: 'Position' }),
  ).toBeChecked();
  // The profile's facts behind its "i" (UX8).
  await tab.getByRole('button', { name: 'About the Position profile' }).click();
  await expect(tab.getByRole('dialog', { name: 'About the Position profile' })).toContainText(
    '10 a month by default (a parameter)',
  );
  await page.keyboard.press('Escape');
  await expect(tab.getByRole('dialog')).toBeHidden();
  await expect(tab.getByText(/Claude is off/)).toHaveCount(1); // no key in the e2e backend

  const select = tab.getByRole('combobox', { name: 'Strategy' });
  await select.selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await expect(tab.getByRole('list', { name: 'Long rules' })).toContainText('SMA(30) 1W');
  await tab.getByRole('button', { name: 'Show signals on the chart' }).click();
  const signals = tab.getByRole('table', { name: 'Signals' });
  const longEntries = signals.getByRole('row', { name: /Long entries/ }).getByRole('cell');
  await expect(longEntries).not.toHaveText('0', { timeout: 30_000 });
  await page.screenshot({ path: 'test-results/strategy-signals.png' });

  // B1: the backtest against buy-and-hold, net of costs.
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const results = await performance(page);
  const trades = results.getByRole('row', { name: /Trades/ });
  await expect(trades.getByRole('cell').last()).toHaveText('1', { timeout: 30_000 }); // buy-and-hold
  await expect(trades.getByRole('cell').first()).not.toHaveText('0');
  await expect(page.getByRole('region', { name: 'Results panel' })).toContainText(
    'Hindsight ceiling',
  );
  await expect(tab.getByRole('table', { name: /Backtest|Performance/ })).toHaveCount(0); // once
  await page.screenshot({ path: 'test-results/strategy-backtest.png' });

  // XY1: the deepest periods under water and the rolling statistics of a window chosen.
  const panel = page.getByRole('region', { name: 'Results panel' });
  await panel.getByRole('tab', { name: 'Risk over time' }).click();
  const periods = panel.getByRole('table', { name: 'Buy & hold drawdown periods' });
  await expect(periods.getByRole('row')).toHaveCount(6); // the header and the 5 deepest
  await expect(periods.getByRole('cell').nth(3)).toHaveText(/^−\d+\.\d{2}%$/);
  const sharpe = panel.getByRole('img', { name: /^Rolling Sharpe \(63 sessions\) at the last/ });
  await expect(sharpe).toHaveAccessibleName(/Strategy −?\d+\.\d{2} · Buy & hold −?\d+\.\d{2}$/);
  await panel.getByRole('radio', { name: '252' }).click();
  await expect(
    panel.getByRole('img', { name: /^Rolling beta to buy & hold \(252 sessions\)/ }),
  ).toBeVisible();
  await page.screenshot({ path: 'test-results/strategy-risk.png' });

  // The Python example in strategies/, with its parameters.
  await select.selectOption({ label: 'breakout_weekly_trend.py' });
  await expect(tab.getByRole('spinbutton', { name: 'Breakout bars' })).toHaveValue('55');
  await expect(signals.getByRole('row', { name: /Short entries/ })).toBeVisible();

  // Save it under a name; it is listed again after a reload.
  await tab.getByRole('textbox', { name: 'Name' }).fill('My breakout');
  await tab.getByRole('button', { name: 'Save strategy' }).click();
  await expect(tab).toContainText('Saved as “My breakout”.');
  await reload(page); // the sidebar's tab is kept (UX8)
  await expect(
    page.getByRole('region', { name: 'Strategy' }).getByRole('option', { name: 'My breakout' }),
  ).toBeAttached();

  // A Swing profile decides on hourly bars: the chart follows.
  await page
    .getByRole('region', { name: 'Strategy' })
    .getByRole('radiogroup', { name: 'Trader profile' })
    .getByRole('radio', { name: 'Swing' })
    .click();
  await expect(page.getByLabel('Price legend')).toContainText('· 1h ·');
});

test('C0: a calendar rule built in the editor, filled at its own open and close', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'New rules strategy' });
  const entry = tab.getByRole('group', { name: 'Long: enter when', exact: true });
  await entry
    .getByRole('combobox', { name: /enter when 1\.1: left/ })
    .selectOption('ind:calendar:weekday');
  await entry.getByRole('combobox', { name: 'Long: enter when fill' }).selectOption('open');
  const exit = tab.getByRole('group', { name: 'Long: exit when', exact: true });
  await exit.getByRole('button', { name: '+ rule' }).click();
  await exit
    .getByRole('combobox', { name: /exit when 1\.1: left/ })
    .selectOption('ind:calendar:weekday');
  await exit.getByRole('combobox', { name: /exit when 1\.1: value/ }).selectOption('Wed');
  await exit.getByRole('combobox', { name: 'Long: exit when fill' }).selectOption('close');
  await page.screenshot({ path: 'test-results/strategy-editor.png' });
  // Every field stays inside its group (FL1).
  for (const group of [entry, exit]) {
    const past = await group.evaluate((box) => {
      const { right } = box.getBoundingClientRect();
      return [...box.querySelectorAll('select, input, button')].filter(
        (e) => e.getBoundingClientRect().right > right,
      ).length;
    });
    expect(past).toBe(0);
  }

  await tab.getByRole('button', { name: 'Done editing' }).click();
  await expect(tab.getByRole('list', { name: 'Long rules' })).toContainText('weekday = Mon');
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const trades = (await performance(page)).getByRole('row', { name: /Trades/ });
  await expect(trades.getByRole('cell').last()).toHaveText('1', { timeout: 30_000 });
  await expect(trades.getByRole('cell').first()).not.toHaveText('0');

  // UX8: a reload keeps the unsaved rules and the run's results, and says so once.
  await expect(tab.getByText('Unsaved changes')).toBeVisible();
  await reload(page);
  await expect(page.getByRole('status').filter({ hasText: 'Draft restored' })).toBeVisible();
  await expect(tab.getByRole('group', { name: 'Long: exit when', exact: true })).toBeVisible(); // editor
  await expect(tab.getByText('Unsaved changes')).toBeVisible();
  await expect(
    page.getByRole('region', { name: 'Results panel' }).getByRole('tab', { name: 'Performance' }),
  ).toHaveAttribute('aria-selected', 'true');
  await expect(trades.getByRole('cell').first()).not.toHaveText('0', { timeout: 30_000 });

  await tab.getByRole('button', { name: 'Done editing' }).click();
  await tab.getByRole('textbox', { name: 'Name' }).fill('Mon to Wed');
  await tab.getByRole('button', { name: 'Save strategy' }).click();
  await expect(tab).toContainText('Saved as “Mon to Wed”.');
  await expect(tab.getByText('Unsaved changes')).toHaveCount(0);
});

test('C1: a strategy described in words, taken into the tab and backtested', async ({ page }) => {
  // The backend has no key in e2e: Claude's answer is stubbed here, the backtest is real.
  const rsi = { indicator: 0, output: 'rsi', ago: 0 };
  const side = { entry_fill: 'next_open', exit_fill: 'next_open' };
  const strategy = {
    kind: 'rules',
    profile: 'position',
    description: '',
    indicators: [{ id: 'rsi', params: { length: 14 }, interval: null }],
    long: {
      entry: [[{ left: rsi, op: 'lt', right: { value: 30, ago: 0 } }]],
      exit: [[{ left: rsi, op: 'gt', right: { value: 70, ago: 0 } }]],
      ...side,
    },
    short: { entry: [], exit: [], ...side },
    filters: [],
  };
  await claudeOn(page);
  await page.route('**/api/assistant/translate', (route) =>
    route.fulfill({
      json: {
        translation: {
          understood: 'קנייה כשה-RSI מתחת ל-30 ויציאה כשהוא מעל 70',
          assumptions: ['RSI של 14 ברים'],
          questions: [],
          name: 'RSI 30/70',
          strategy,
          python: null,
          run: { symbol: 'NVDA', interval: '1D', start: '2015-01-02', end: null },
        },
        history: [
          { role: 'user', text: 'x' },
          { role: 'assistant', text: '{}' },
        ],
        usage: {
          model: 'claude-opus-5-5',
          calls: 1,
          input_tokens: 9120,
          output_tokens: 2840,
          cache_read_tokens: 3000,
          cache_write_tokens: 0,
          cost_usd: 0.0941,
        },
      },
    }),
  );
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab.getByLabel('In your own words').fill('תקנה כשה-RSI מתחת ל-30 ותמכור מעל 70');
  await tab.getByRole('button', { name: 'Translate' }).click();
  const shown = tab.getByRole('region', { name: "Claude's answer" });
  await expect(shown).toContainText('RSI של 14 ברים');
  await expect(shown).toContainText('about $0.09 · Claude Opus 5.5');
  await page.screenshot({ path: 'test-results/strategy-claude.png' });

  await shown.getByRole('button', { name: 'Use this strategy' }).click();
  await expect(tab.getByRole('combobox', { name: 'Strategy' })).toHaveValue('claude:RSI 30/70');
  await expect(page.getByLabel('Price legend')).toContainText('NVIDIA Corporation · 1D');
  await expect(tab.getByLabel('From', { exact: true })).toHaveValue('02/01/2015');
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const trades = (await performance(page)).getByRole('row', { name: /Trades/ });
  await expect(trades.getByRole('cell').last()).toHaveText('1', { timeout: 30_000 });
  await expect(trades.getByRole('cell').first()).not.toHaveText('0');
});

test('C2: research in depth on a backtest, explained, saved and reopened', async ({ page }) => {
  // The backend has no key in e2e: Claude's reading is stubbed here, the research is real.
  await claudeOn(page);
  await page.route('**/api/research/explain', (route) =>
    route.fulfill({
      json: {
        text: 'The run lost to buy-and-hold in most years and did not survive higher costs.',
        usage: {
          model: 'claude-opus-5-5',
          calls: 1,
          input_tokens: 4200,
          output_tokens: 600,
          cache_read_tokens: 0,
          cache_write_tokens: 0,
          cost_usd: 0.0288,
        },
      },
    }),
  );
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  await expect(tab.getByText(/Done: its numbers are in the results/)).toBeVisible({
    timeout: 30_000,
  });
  await tab.getByRole('button', { name: 'Research', exact: true }).click();
  const view = tab.getByRole('region', { name: 'Research results' });
  await expect(view).toContainText('variations were tried', { timeout: 60_000 });
  await expect(view.getByRole('table', { name: 'By year' })).toBeVisible();
  await expect(view.getByRole('table', { name: 'Costs' })).toBeVisible();
  await expect(view.getByRole('img')).toHaveAccessibleName(/shuffled copies/);
  await view.getByRole('button', { name: 'Explain in words' }).click();
  await expect(view).toContainText('did not survive higher costs');
  await view.getByRole('heading', { name: 'Luck check' }).scrollIntoViewIfNeeded();
  await page.screenshot({ path: 'test-results/strategy-research.png' });

  await tab.getByRole('textbox', { name: 'Research name' }).fill('MA cross research');
  await tab.getByRole('button', { name: 'Save research' }).click();
  await expect(tab).toContainText('Saved as “MA cross research”.');
  await reload(page); // the sidebar's tab is kept (UX8)
  const saved = page
    .getByRole('region', { name: 'Strategy' })
    .getByRole('combobox', { name: 'Saved research' });
  await saved.selectOption('MA cross research');
  const reopened = page.getByRole('region', { name: 'Research results' });
  await expect(reopened).toContainText('variations were tried');
  await expect(reopened).toContainText('did not survive higher costs'); // kept with it
});

test('C3: ideas toward a goal, shown on the chart and researched in sample', async ({ page }) => {
  // The backend has no key in e2e: Claude's ideas are stubbed here, the runs on the chart are real.
  const rsi = { indicator: 0, output: 'rsi', ago: 0 };
  const side = { entry_fill: 'next_open', exit_fill: 'next_open' };
  const metrics = (cagr: number) => ({
    net_profit: cagr * 1e6,
    total_return: cagr * 10,
    cagr,
    volatility: null,
    sharpe: 0.8,
    sortino: null,
    max_drawdown: -0.2,
    max_drawdown_bars: 10,
    calmar: null,
    trades: 12,
    win_rate: 0.5,
    profit_factor: 1.4,
    expectancy: null,
    avg_r: null,
    exposure: 0.4,
  });
  const idea = {
    id: 'i1',
    revision: 1,
    tried: 3,
    idea: {
      goal: 'פחות עסקאות, ירידות קטנות יותר',
      symbol: 'NVDA',
      interval: '1D',
      settings: { capital: 100000, cost_pct: 0.05, decide_after: 5, reversal_window: null },
      split: {
        first: '2015-01-02',
        in_sample_until: '2021-12-31',
        split: '2022-01-03',
        last: '2024-12-31',
        in_sample_bars: 1762,
        out_of_sample_bars: 755,
      },
      name: 'RSI 30/70',
      summary: 'קנייה כשה-RSI מתחת ל-30, יציאה מעל 70',
      why: 'קונה ירידות בתוך המגמה.',
      risks: ['ירידה ארוכה משאירה אותו מתחת ל-30.'],
      strategy: {
        kind: 'rules',
        profile: 'position',
        description: '',
        indicators: [{ id: 'rsi', params: { length: 14 }, interval: null }],
        long: {
          entry: [[{ left: rsi, op: 'lt', right: { value: 30, ago: 0 } }]],
          exit: [[{ left: rsi, op: 'gt', right: { value: 70, ago: 0 } }]],
          ...side,
        },
        short: { entry: [], exit: [], ...side },
        filters: [],
      },
      error: null,
      in_sample: { strategy: metrics(0.12), buy_and_hold: metrics(0.1) },
      out_of_sample: { strategy: metrics(0.02), buy_and_hold: metrics(0.08) },
      warnings: ['Out of sample it trailed buy-and-hold (2.0% against 8.0% a year).'],
      model: 'claude-opus-5-5',
      source: 'claude',
    },
  };
  let proposed = false;
  await claudeOn(page);
  await page.route('**/api/ideas', (route) => route.fulfill({ json: proposed ? [idea] : [] }));
  await page.route('**/api/ideas/propose', (route) => {
    proposed = true;
    return route.fulfill({
      json: {
        ideas: [idea],
        usage: {
          model: 'claude-opus-5-5',
          calls: 1,
          input_tokens: 9000,
          output_tokens: 3000,
          cache_read_tokens: 0,
          cache_write_tokens: 0,
          cost_usd: 0.096,
        },
      },
    });
  });
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await section(tab, 'Ideas');
  await tab.getByLabel('Your goal').fill('פחות עסקאות, ירידות קטנות יותר');
  await tab.getByRole('button', { name: 'Propose ideas' }).click();
  const card = tab.getByRole('region', { name: 'Idea: RSI 30/70' });
  await expect(card).toContainText('3 ideas tried for this goal on NVDA');
  await expect(card.getByRole('list', { name: 'Warnings' })).toContainText('trailed buy-and-hold');
  await card.scrollIntoViewIfNeeded();
  await page.screenshot({ path: 'test-results/strategy-ideas.png' });

  await card.getByRole('button', { name: 'Show on chart' }).click();
  await expect(tab.getByRole('combobox', { name: 'Strategy' })).toHaveValue('claude:RSI 30/70');
  await expect(page.getByLabel('Price legend')).toContainText('NVIDIA Corporation · 1D');
  const signals = tab.getByRole('table', { name: 'Signals' });
  await expect(signals.getByRole('row', { name: /Long entries/ }).getByRole('cell')).not.toHaveText(
    '0',
    { timeout: 30_000 },
  );

  // B2: the idea over its whole range in the results panel, the split marked (a real run).
  await card.getByRole('button', { name: 'Results' }).click();
  const results = page.getByRole('region', { name: 'Results panel' });
  await expect(results).toContainText('out of sample from 03/01/2022', { timeout: 30_000 });
  await expect(results.getByRole('img')).toHaveAccessibleName(/strategy ended at/);
  await expect(results).toContainText('Out of sample →');

  await card.getByRole('button', { name: 'Research deeper (in sample)' }).click();
  await expect(tab).toContainText('in sample only, to 31/12/2021');
  await expect(tab.getByLabel('To', { exact: true })).toHaveValue('31/12/2021');
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  await tab.getByRole('button', { name: 'Research', exact: true }).click({ timeout: 30_000 });
  const view = tab.getByRole('region', { name: 'Research results' });
  await expect(view).toContainText('variations were tried', { timeout: 60_000 });
  await expect(view).toContainText('to 31/12/2021'); // the research stops at the split
});

test('B2: the results under the chart, the trades on it, by side and by month', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const panel = page.getByRole('region', { name: 'Results panel' });
  await expect(panel.getByRole('img')).toHaveAccessibleName(/strategy ended at/, {
    timeout: 30_000,
  });
  await expect(tab.getByRole('button', { name: 'Hide trades on the chart' })).toBeVisible();
  await expect(panel.getByRole('combobox', { name: 'Scale' })).toHaveValue('auto');
  await page.screenshot({ path: 'test-results/strategy-results.png' });

  await panel.getByRole('tab', { name: 'Performance' }).click();
  await expect(panel.getByRole('table', { name: 'Trades by side' })).toContainText('Win rate');
  await panel.getByRole('tab', { name: 'Trades' }).click();
  const trades = panel.getByRole('table', { name: 'Trades' });
  await expect(trades.getByRole('row')).not.toHaveCount(1); // the header and the trades
  await trades.getByRole('button', { name: 'Show trade 1 on the chart' }).click();
  await panel.getByRole('tab', { name: 'Calendar' }).click();
  await expect(panel.getByRole('table', { name: 'Monthly returns' })).toContainText('Jan');
  await expect(panel.getByLabel('Key numbers')).toContainText('Net profit');
  await page.screenshot({ path: 'test-results/strategy-results-monthly.png' });

  await panel.getByRole('button', { name: 'Close the results' }).click();
  await expect(panel).toBeHidden();
  await tab.getByRole('button', { name: 'Open the results' }).click();
  await expect(panel).toBeVisible();
  await reload(page); // UX8: the run is kept and computed again, on the tab it was on
  await expect(
    page.getByRole('region', { name: 'Results panel' }).getByRole('tab', { name: 'Calendar' }),
  ).toHaveAttribute('aria-selected', 'true');
  await expect(
    page
      .getByRole('region', { name: 'Results panel' })
      .getByRole('table', { name: 'Monthly returns' }),
  ).toContainText('Jan', { timeout: 30_000 });
});

test('B3: a position size saved with the strategy, and every cost of a fill', async ({ page }) => {
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await tab.getByLabel('Position size').selectOption('equity');
  const share = tab.getByRole('spinbutton', { name: '% of the equity' });
  await share.fill('50');
  await share.press('Enter');
  await expect(tab).toContainText('Trades 50% of the equity.');
  await tab.getByText('More costs').click();
  const borrow = tab.getByRole('spinbutton', { name: 'Short borrow % a year' });
  await borrow.fill('3');
  await borrow.press('Enter');
  // The backtest's (the folded leaderboard has its own).
  const slippage = tab.getByRole('spinbutton', { name: 'Slippage, bps' });
  await slippage.fill('5');
  await slippage.press('Enter');
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  await performance(page);
  await expect(page.getByRole('region', { name: 'Results panel' })).toContainText(
    'each trade with 50% of the equity',
    { timeout: 30_000 },
  );
  await page.screenshot({ path: 'test-results/strategy-sizing.png' });
  // A fixed risk needs a stop: this example has one (3 ATR), so it can be chosen.
  await tab.getByLabel('Position size').selectOption('risk');
  await expect(tab.getByRole('spinbutton', { name: '% of the equity at risk' })).toHaveValue('1');
});

test('B4: a sweep, a walk-forward and the luck check, each point counted', async ({ page }) => {
  test.setTimeout(180_000);
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  const evaluate = await section(tab, 'Evaluate');
  await expect(evaluate.getByText(/^11 points\./)).toBeVisible({ timeout: 30_000 }); // SMA 10 to 30
  await evaluate.getByRole('button', { name: 'Sweep' }).click();
  const panel = page.getByRole('region', { name: 'Results panel' });
  const grid = panel.getByRole('table', { name: 'Sweep' });
  await expect(grid.locator('[aria-current="true"]')).toHaveCount(1, { timeout: 60_000 });
  await expect(panel).toContainText('configurations of these rules tried on');
  await expect(panel).toContainText('Saved as the idea');
  await page.screenshot({ path: 'test-results/strategy-sweep.png' });

  await evaluate.getByRole('button', { name: 'Walk-forward' }).click();
  const windows = panel.getByRole('table', { name: 'Windows' });
  await expect(windows.getByRole('row')).not.toHaveCount(1, { timeout: 60_000 });
  await expect(panel.getByRole('img')).toHaveAccessibleName(/strategy ended at/);
  await expect(panel).toContainText('Efficiency');
  await page.screenshot({ path: 'test-results/strategy-walk-forward.png' });

  await evaluate.getByRole('button', { name: 'Luck & skill' }).click();
  await expect(panel.getByRole('table', { name: 'The trades redrawn' })).toContainText('Median', {
    timeout: 30_000,
  });
  await expect(panel).toContainText('Probabilistic Sharpe');
  await page.screenshot({ path: 'test-results/strategy-luck.png' });

  // Both chosen points are ideas (in the Ideas section); one walks forward again from its card.
  await section(tab, 'Ideas');
  const swept = tab.getByRole('region', { name: /, swept$/ });
  await expect(swept).toContainText('Whole range');
  await expect(tab.getByRole('region', { name: /, walk-forward$/ })).toContainText('Out of sample');
  await panel.getByRole('tab', { name: 'Sweep' }).click();
  await expect(grid).toBeVisible(); // kept, not run again
  await swept.getByRole('button', { name: 'Walk-forward' }).click();
  await expect(panel.getByRole('tab', { name: 'Walk-forward' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(windows.getByRole('row')).not.toHaveCount(1, { timeout: 60_000 });
});

test('B5: the strategy over the watchlist, its portfolio and the screener', async ({ page }) => {
  test.setTimeout(120_000);
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await section(tab, 'Evaluate');
  const across = tab.getByRole('region', { name: 'Across the watchlist' });
  await expect(across).toContainText('symbols. The bars come from the cache');
  await across.getByRole('button', { name: 'Run on watchlist' }).click();
  const panel = page.getByRole('region', { name: 'Results panel' });
  const symbols = panel.getByRole('table', { name: 'Symbols' });
  await expect(symbols.getByRole('row')).not.toHaveCount(1, { timeout: 60_000 });
  await expect(symbols).toContainText('AAPL');
  await page.screenshot({ path: 'test-results/strategy-watchlist.png' });

  await panel.getByRole('tab', { name: 'All symbols together' }).click();
  await expect(panel.getByRole('img')).toHaveAccessibleName(/strategy ended at/);
  await panel.getByRole('radio', { name: 'Risk parity' }).click();
  await expect(panel).toContainText('volatility a year (by its HAR forecast');
  await page.screenshot({ path: 'test-results/strategy-portfolio.png' });

  // E4: the same run by sector. The Default watchlist holds the three technology stocks without
  // their ETF: against the three held in equal weight.
  await panel.getByRole('tab', { name: 'Sectors' }).click();
  const sectors = panel.getByRole('table', { name: 'Sectors' });
  await expect(sectors.getByRole('row', { name: /Information Technology/ })).toContainText(
    'Its symbols',
  );
  await expect(sectors.getByRole('row', { name: /No sector/ })).toBeVisible();
  await expect(sectors.getByRole('row', { name: /All sectors/ })).toBeVisible();
  await expect(panel.getByRole('img')).toHaveAccessibleName(/strategy ended at/);
  await expect(panel).toContainText('Information Technology: its 3 symbols alone');
  await sectors.getByRole('button', { name: 'No sector' }).click();
  await expect(panel).toContainText('No sector: its');
  await page.screenshot({ path: 'test-results/strategy-sectors.png' });

  await across.getByRole('button', { name: 'Screen' }).click();
  const screener = panel.getByRole('table', { name: 'Screener' });
  await expect(screener.getByRole('row')).not.toHaveCount(1, { timeout: 60_000 });
  await expect(panel).toContainText('symbols pass the filters');
  await page.screenshot({ path: 'test-results/strategy-screener.png' });
  await screener.getByRole('button', { name: 'MSFT' }).click();
  await expect(page.getByLabel('Price legend')).toContainText('Microsoft');
  await expect(tab.getByRole('button', { name: 'Hide signals' })).toBeVisible();
});

test('B6: practice by hand in a replay, then the strategy and buy-and-hold beside it', async ({
  page,
}) => {
  test.setTimeout(120_000);
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  const bar = page.getByRole('toolbar', { name: 'Bar replay' });
  await bar.getByRole('button', { name: 'Start at a random bar' }).click();
  await bar.getByRole('button', { name: 'Practice' }).click();
  const panel = page.getByRole('region', { name: 'Results panel' });
  await expect(panel.getByRole('tab')).toHaveText(['Practice']);

  await bar.getByLabel('Stop %').fill('5');
  await bar.getByRole('button', { name: 'Buy' }).click();
  for (let i = 0; i < 6; i += 1) await bar.getByRole('button', { name: 'Next bar' }).click();
  await expect(bar.getByLabel('Your practice')).toContainText(/You [+−]?\d/, { timeout: 30_000 });
  await expect(panel).toContainText('The strategy stays hidden', { timeout: 30_000 });
  await bar.getByRole('button', { name: 'Close' }).click();
  for (let i = 0; i < 2; i += 1) await bar.getByRole('button', { name: 'Next bar' }).click();
  await page.screenshot({ path: 'test-results/strategy-practice.png' });

  await bar.getByRole('button', { name: 'End practice' }).click();
  const table = panel.getByRole('table', { name: 'Practice' });
  await expect(table.getByRole('row').first()).toContainText('YouStrategyBuy & hold', {
    timeout: 30_000,
  });
  await expect(panel.getByRole('table', { name: 'Practice sessions' })).toContainText('AAPL');
  await expect(panel.getByRole('table', { name: 'Trades' })).toContainText('long');
  await page.screenshot({ path: 'test-results/strategy-practice-ended.png' });
});

test('B6: the learn pages on backtesting, sizing and the profiles open from the tab', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab.getByRole('button', { name: 'About the Position profile' }).click();
  await tab.getByRole('link', { name: "What the Position profile's numbers mean" }).click();
  const profile = page.getByRole('complementary', { name: 'The Position profile' });
  await expect(profile).toContainText('about 252 daily bars a year');
  await expect(profile.locator('.katex').first()).toBeVisible();
  await page.keyboard.press('Escape'); // the drawer covers the sidebar's button

  await openLearnPage(page, 'Backtesting honestly');
  const honest = page.getByRole('complementary', { name: 'Backtesting honestly' });
  await expect(honest).toContainText('Lookahead');
  await expect(honest.getByRole('region', { name: 'Replay exercise' })).toBeVisible();
  await page.screenshot({ path: 'test-results/learn-backtesting-honestly.png' });
  await page.keyboard.press('Escape');

  await openLearnPage(page, 'Position sizing');
  const sizing = page.getByRole('complementary', { name: 'Position sizing' });
  await sizing.getByRole('heading', { name: 'The Kelly fraction' }).scrollIntoViewIfNeeded();
  await expect(sizing).toContainText('half Kelly');
  await page.screenshot({ path: 'test-results/learn-position-sizing.png' });
});

test('B7a: a leaderboard run in the background, ranked, its top saved and opened', async ({
  page,
}) => {
  test.setTimeout(180_000);
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  const board = await section(tab, 'Leaderboard');
  // Its method behind the "?" (UX8).
  await board.getByRole('button', { name: 'How the leaderboard ranks' }).click();
  await expect(board.getByRole('dialog', { name: 'How the leaderboard ranks' })).toContainText(
    'Ranked by median Deflated Sharpe',
  );
  await page.keyboard.press('Escape');
  await expect(board.getByRole('button', { name: 'How the leaderboard ranks' })).toBeFocused();
  await board.getByRole('radio', { name: 'Long-term' }).click();
  await expect(board).toContainText('Weekly trend (11 points)');
  const symbols = board.getByRole('textbox', { name: 'Symbols' });
  await symbols.fill('AAPL, NVDA');
  await symbols.blur();
  // The e2e data has one long history (AAPL): shorter windows give it enough trades.
  await board.getByLabel('In sample, years').fill('5');
  await board.getByLabel('Out of sample, years').fill('2');
  await board.getByLabel('Out of sample, years').blur();
  await board.getByRole('button', { name: 'Run' }).click();
  // This run's, not an earlier spec's (agents.spec leaves a long-term run on synthetic symbols).
  await expect
    .poll(
      async () => {
        const { run } = (await (await page.request.get('/api/leaderboard/long_term')).json()) as {
          run: { status: string; config: { symbols: string[] } } | null;
        };
        return run && `${run.status} ${run.config.symbols.join(',')}`;
      },
      { timeout: 150_000, intervals: [1000] },
    )
    .toBe('done AAPL,NVDA');
  await expect(board).toContainText('is seen only by the chosen model', { timeout: 30_000 });
  const rows = board.getByRole('table', { name: 'Leaderboard rows' });
  // The header, 7 families x 2 sides and the top row's detail under it (its own tables aside).
  await expect(rows.locator(':scope > * > tr')).toHaveCount(16);
  await expect(board.getByText(/^Holdout from /)).toHaveCount(1); // the top row's, shown in full
  // No table is cut at its right (BT0): the columns are half the panel at these widths.
  for (const width of [1440, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const table of await board.getByRole('table').all()) {
      const cut = await table.evaluate((el) => {
        const own = el.parentElement ?? el;
        return el.getBoundingClientRect().right - own.getBoundingClientRect().right;
      });
      const name = (await table.getAttribute('aria-label')) ?? 'a table';
      expect(cut, `${name} at ${String(width)}`).toBeLessThan(1);
    }
  }
  await rows.scrollIntoViewIfNeeded();
  await page.screenshot({ path: 'test-results/leaderboard.png' });

  await board.getByRole('button', { name: /^Save as v/ }).click();
  await expect(board.getByRole('status')).toContainText('Saved as “Long-term — v1', {
    timeout: 60_000,
  });
  await board.getByRole('button', { name: 'Open in the tab' }).click();
  await expect(tab.getByRole('combobox', { name: 'Strategy' })).toHaveValue(/Long-term — v1/);
});
