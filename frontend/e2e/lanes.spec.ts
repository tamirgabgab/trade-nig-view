import { expect, test } from '@playwright/test';

import { freshStart, openTab, present } from './fixtures.ts';

// LK9 (ADR 0220): a watcher's rule and an Expression indicator's as 0/1 lanes under the chart.

const GATE = 'at_least(2, close > sma(20), rsi(14) < 60, close > open)';
const RULE = {
  kind: 'watcher',
  rearm_bars: 3,
  filters: {
    indicators: [
      { id: 'rsi', params: { length: 14 } },
      { id: 'sma', params: { length: 20 } },
    ],
    groups: [
      {
        op: 'or',
        rows: [
          { left: { indicator: 0, output: 'rsi' }, op: 'lt', right: { value: 45 } },
          { left: { field: 'price' }, op: 'gt', right: { indicator: 1, output: 'ma' } },
        ],
      },
      { op: 'and', rows: [{ left: { expr: GATE } }] },
    ],
  },
};

test('LK9: a watcher’s rule in lanes, from the Watch board and the Alerts list', async ({
  page,
}) => {
  await freshStart(page);
  const made = (await (
    await page.request.post('/api/alerts', {
      data: { symbol: 'AAPL', title: 'Dip or trend', trigger: 'rearm', rule: RULE },
    })
  ).json()) as { id: string };
  try {
    await page.keyboard.press('Alt+Shift+8');
    const row = page
      .getByRole('region', { name: 'Watch board rows' })
      .getByRole('row')
      .filter({ hasText: 'Dip or trend' });
    await row.getByRole('button', { name: 'Logic analyzer: Dip or trend on AAPL' }).click();

    const lanes = page.getByRole('region', { name: 'Logic analyzer' });
    const lane = lanes.locator('[data-lane]');
    await expect(lane).toHaveCount(6);
    await expect(lanes).toContainText('1D bars, adjusted');
    await expect(lane.nth(0)).toContainText('Rule');
    await expect(lane.nth(1)).toContainText('any of');
    await expect(lane.nth(2)).toContainText(/RSI 14 RSI < 45\.00\(\d+\.\d\d\)/); // its value on the bar
    // The rule on the bar is its groups' "and".
    const state = async (k: number) => lane.nth(k).locator('[data-state]').textContent();
    const groups = [await state(1), await state(4)];
    expect(await state(0)).toBe(groups.every((s) => s === '1') ? '1' : '0');
    await page.screenshot({ path: 'test-results/lanes.png' });

    // The expression opens into its parts, a group folds.
    await lanes.getByRole('button', { name: GATE }).click();
    await expect(lane).toHaveCount(9);
    await expect(lane.nth(6)).toContainText('close > sma(20)');
    await page.screenshot({ path: 'test-results/lanes-open.png' });
    await lanes.getByRole('button', { name: 'any of' }).click();
    await expect(lane).toHaveCount(7);

    // The bar under the pointer, and a firing on one of them.
    const chart = page.getByTestId('chart-canvas');
    const box = present(await chart.boundingBox(), 'the chart');
    const marks = lanes.locator('[data-mark]');
    let seen = '';
    for (let x = box.width - 90; x > box.width / 2 && seen === ''; x -= 6) {
      await page.mouse.move(box.x + x, box.y + 100);
      if ((await marks.count()) > 0) seen = (await marks.textContent()) ?? '';
    }
    expect(seen).toMatch(/△ Would have fired: not in the log|× Not fired: re-arm/);
    await page.screenshot({ path: 'test-results/lanes-hover.png' });

    // The symbol follows the chart; another interval asks to go back.
    await page.locator('tr[data-symbol="MSFT"]').click();
    await expect(page.getByLabel('Price legend')).toContainText('Microsoft');
    await expect(lane).toHaveCount(7);
    await page.getByRole('button', { name: '1 week' }).click();
    await expect(lanes).toContainText('It reads 1D bars; this chart shows 1W.');
    await page.screenshot({ path: 'test-results/lanes-interval.png' });
    await lanes.getByRole('button', { name: 'Show 1D bars' }).click();
    await expect(lane).toHaveCount(7);
    await lanes.getByRole('button', { name: 'Close the Logic analyzer' }).click();
    await expect(lanes).toBeHidden();

    await openTab(page, 'Alerts');
    await page.getByRole('tab', { name: 'Watchers' }).click();
    await page.getByRole('button', { name: 'Logic analyzer: Dip or trend' }).click();
    await expect(page.getByLabel('Price legend')).toContainText('Apple');
    await expect(lane).toHaveCount(6);
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('LK9: an expression on the chart in lanes; a number has none', async ({ page }) => {
  await freshStart(page);
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type('expression');
  await expect(dialog.getByRole('option').first()).toContainText('Expression');
  await page.keyboard.press('Enter');
  await page.mouse.move(0, 0);
  const pane = page.getByRole('list', { name: 'Expr pane' });
  await pane.getByRole('button', { name: /^Logic analyzer: Expr/ }).click();
  const lanes = page.getByRole('region', { name: 'Logic analyzer' });
  await expect(lanes).toContainText('This expression is a number: compare it');
  await page.screenshot({ path: 'test-results/lanes-number.png' });

  await pane.getByRole('button', { name: /^Edit settings: Expr/ }).click();
  const input = page.getByRole('textbox', { name: 'Expression', exact: true });
  await input.fill('close > sma(20) and rsi(14) < 60');
  await input.press('Tab');
  await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
  const lane = lanes.locator('[data-lane]');
  await expect(lane).toHaveCount(3); // the expression, then its two parts
  const states = await lane.locator('[data-state]').allTextContents();
  expect(states[0]).toBe(states[1] === '1' && states[2] === '1' ? '1' : '0');
  await page.screenshot({ path: 'test-results/lanes-expression.png' });
});
