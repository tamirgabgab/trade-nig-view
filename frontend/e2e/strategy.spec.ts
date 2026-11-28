import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('Strategy tab: a profile, an example and a Python file, their signals, save and reload', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await expect(tab.getByRole('button', { name: 'Position' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await expect(tab).toContainText('10 a month by default (a parameter)');
  await expect(tab).toContainText('Claude is off'); // no ANTHROPIC_API_KEY in the e2e backend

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
  const results = tab.getByRole('table', { name: 'Backtest results' });
  const trades = results.getByRole('row', { name: /Trades/ });
  await expect(trades.getByRole('cell').last()).toHaveText('1', { timeout: 30_000 }); // buy-and-hold
  await expect(trades.getByRole('cell').first()).not.toHaveText('0');
  await expect(tab).toContainText('Hindsight ceiling');
  await results.scrollIntoViewIfNeeded();
  await page.screenshot({ path: 'test-results/strategy-backtest.png' });

  // The Python example in strategies/, with its parameters.
  await select.selectOption({ label: 'breakout_weekly_trend.py' });
  await expect(tab.getByRole('spinbutton', { name: 'Breakout bars' })).toHaveValue('55');
  await expect(signals.getByRole('row', { name: /Short entries/ })).toBeVisible();

  // Save it under a name; it is listed again after a reload.
  await tab.getByRole('textbox', { name: 'Name' }).fill('My breakout');
  await tab.getByRole('button', { name: 'Save strategy' }).click();
  await expect(tab).toContainText('Saved as “My breakout”.');
  await page.reload();
  await page.getByRole('button', { name: 'Show strategy' }).click();
  await expect(
    page.getByRole('region', { name: 'Strategy' }).getByRole('option', { name: 'My breakout' }),
  ).toBeAttached();

  // A Swing profile decides on hourly bars: the chart follows.
  await page
    .getByRole('region', { name: 'Strategy' })
    .getByRole('button', { name: 'Swing' })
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
  const entry = tab.getByRole('group', { name: 'Long: enter when' });
  await entry
    .getByRole('combobox', { name: /enter when 1\.1: left/ })
    .selectOption('ind:calendar:weekday');
  await entry.getByRole('combobox', { name: 'Long: enter when fill' }).selectOption('open');
  const exit = tab.getByRole('group', { name: 'Long: exit when' });
  await exit.getByRole('button', { name: '+ rule' }).click();
  await exit
    .getByRole('combobox', { name: /exit when 1\.1: left/ })
    .selectOption('ind:calendar:weekday');
  await exit.getByRole('combobox', { name: /exit when 1\.1: value/ }).selectOption('Wed');
  await exit.getByRole('combobox', { name: 'Long: exit when fill' }).selectOption('close');
  await page.screenshot({ path: 'test-results/strategy-editor.png' });

  await tab.getByRole('button', { name: 'Done editing' }).click();
  await expect(tab.getByRole('list', { name: 'Long rules' })).toContainText('weekday = Mon');
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const trades = tab
    .getByRole('table', { name: 'Backtest results' })
    .getByRole('row', { name: /Trades/ });
  await expect(trades.getByRole('cell').last()).toHaveText('1', { timeout: 30_000 });
  await expect(trades.getByRole('cell').first()).not.toHaveText('0');
  await tab.getByRole('textbox', { name: 'Name' }).fill('Mon to Wed');
  await tab.getByRole('button', { name: 'Save strategy' }).click();
  await expect(tab).toContainText('Saved as “Mon to Wed”.');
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
  await page.route('**/api/assistant', (route) =>
    route.fulfill({
      json: { enabled: true, models: [{ id: 'claude-opus-5-5', label: 'Claude Opus 5.5' }] },
    }),
  );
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
  await expect(tab.getByLabel('From', { exact: true })).toHaveValue('2015-01-02');
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const trades = tab
    .getByRole('table', { name: 'Backtest results' })
    .getByRole('row', { name: /Trades/ });
  await expect(trades.getByRole('cell').last()).toHaveText('1', { timeout: 30_000 });
  await expect(trades.getByRole('cell').first()).not.toHaveText('0');
});

test('C2: research in depth on a backtest, explained, saved and reopened', async ({ page }) => {
  // The backend has no key in e2e: Claude's reading is stubbed here, the research is real.
  await page.route('**/api/assistant', (route) =>
    route.fulfill({
      json: { enabled: true, models: [{ id: 'claude-opus-5-5', label: 'Claude Opus 5.5' }] },
    }),
  );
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
  await expect(tab.getByRole('table', { name: 'Backtest results' })).toBeVisible({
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
  await page.reload();
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const saved = page
    .getByRole('region', { name: 'Strategy' })
    .getByRole('combobox', { name: 'Saved research' });
  await saved.selectOption('MA cross research');
  const reopened = page.getByRole('region', { name: 'Research results' });
  await expect(reopened).toContainText('variations were tried');
  await expect(reopened).toContainText('did not survive higher costs'); // kept with it
});
