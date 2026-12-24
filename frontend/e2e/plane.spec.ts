import { expect, test, type Page } from '@playwright/test';

import { freshStart, openTab } from './fixtures.ts';
import { LANES } from './guideWalk.ts';

// LK10 (ADR 0227): two numbers of a rule against each other, and where the rule is true.

const panel = (page: Page) => page.locator('#side-panel');

test('LK10: any two numbers, the region of a typed condition and the trail', async ({ page }) => {
  await freshStart(page);
  await openTab(page, 'Phase plane');
  const side = panel(page);
  const chart = side.getByRole('img', { name: /^rsi\(14\) across, adx\(14\) up/ });
  await expect(chart).toBeVisible();
  await expect(chart.locator('[data-points] circle')).toHaveCount(250);
  await expect(chart.locator('[data-trail] line')).toHaveCount(30);
  await expect(chart.locator('[data-region] rect')).toHaveCount(1);
  await expect(side).toContainText(/→ \d+\.\d\d · ↑ \d+\.\d\d · (not )?true/);
  await expect(side).toContainText(/True on \d+ of 250 bars/);
  await page.screenshot({ path: 'test-results/plane.png' });

  await side.getByLabel('Trail').selectOption('60 bars');
  await expect(chart.locator('[data-trail] line')).toHaveCount(60);
  // Another condition, then none: no region and no verdict.
  const where = side.getByLabel('True where (optional)', { exact: true });
  await where.fill('rsi(14) < 40 or adx(14) > 30');
  await where.blur();
  await expect(chart.locator('[data-region] rect')).toHaveCount(2);
  await expect(side.getByLabel('Start from')).toHaveValue('-1');
  await where.fill('');
  await where.blur();
  await expect(chart.locator('[data-region] rect')).toHaveCount(0);
  await expect(side).not.toContainText('True on');
  // A wrong text says so and leaves the picture.
  const across = side.getByLabel('Across', { exact: true });
  await across.fill('rsi(');
  await across.blur();
  await expect(side.getByRole('alert')).toContainText('column');
  await expect(chart).toBeVisible();

  await side.getByLabel('Start from').selectOption('RSI and distance from SMA 200');
  await expect(side.getByRole('img', { name: /sma\(200\)/ })).toBeVisible();
  await side.getByRole('button', { name: 'Widen the panel' }).click();
  await expect(side.getByLabel('Across', { exact: true })).toHaveValue('rsi(14)');
  await expect(side).toContainText(/100 \* \(close \/ sma\(200\) - 1\) −?\d+\.\d\d · (not )?true/);
  await page.screenshot({ path: 'test-results/plane-wide.png' });
});

test('LK10: a watcher’s rule from the Watch board, its numbers and the condition held', async ({
  page,
}) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  try {
    await page.keyboard.press('Alt+Shift+8');
    await page.getByRole('button', { name: `Phase plane: ${LANES.title} on AAPL` }).click();
    const side = panel(page);
    await expect(side.getByLabel('Show')).toHaveValue(`watcher:${made.id}`);
    await expect(side).toContainText('AAPL, 1D bars, adjusted');
    const across = side.getByRole('combobox', { name: 'Across' });
    const up = side.getByRole('combobox', { name: 'Up' });
    const picked = async () => [
      await across.locator('option:checked').textContent(),
      await up.locator('option:checked').textContent(),
    ];
    expect(await picked()).toEqual(['RSI 14 RSI', 'Price vs SMA 20']);
    await page.screenshot({ path: 'test-results/plane-watcher.png' });
    // The number of the other axis: the two change places.
    await across.selectOption('Price vs SMA 20');
    await expect.poll(picked).toEqual(['Price vs SMA 20', 'RSI 14 RSI']);

    // It follows the chart's symbol, on its own bars whatever the chart shows.
    await page.getByRole('button', { name: '1 week' }).click();
    await expect(side).toContainText('AAPL, 1D bars, adjusted');
    await openTab(page, 'Alerts');
    await page.getByRole('tab', { name: 'Watchers' }).click();
    await page.getByRole('button', { name: `Phase plane: ${LANES.title}` }).click();
    await expect(side.getByLabel('Show')).toHaveValue(`watcher:${made.id}`);
    expect(await picked()).toEqual(['RSI 14 RSI', 'Price vs SMA 20']);
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('LK10: an expression on the chart, and a replay that ends the plane at its bar', async ({
  page,
}) => {
  await freshStart(page);
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  await page.keyboard.type('expression');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await expect(dialog.getByRole('option').first()).toContainText('Expression');
  await page.keyboard.press('Enter');
  await page.mouse.move(0, 0);
  const pane = page.getByRole('list', { name: 'Expr pane' });
  await pane.getByRole('button', { name: /^Phase plane: Expr/ }).click();
  const side = panel(page);
  await expect(side.getByRole('alert')).toContainText('This expression is a number: compare it');

  // Two parts are its axes, the third one holds it back.
  await pane.getByRole('button', { name: /^Edit settings: Expr/ }).click();
  const input = page.getByRole('textbox', { name: 'Expression', exact: true });
  await input.fill('rsi(14) < 60 and adx(14) > 15 and close < 1');
  await input.press('Tab');
  await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
  await expect(side).toContainText(
    'Nothing is shaded: a condition below, held as it is on the last bar, blocks the rule',
  );
  const held = side.getByRole('list', { name: 'Held as on the last bar' }).getByRole('listitem');
  await expect(held).toHaveText('✗ falseclose < 1blocks');
  const chart = side.getByRole('img', { name: /across/ });
  await expect(chart.locator('[data-region] rect')).toHaveCount(0);
  await page.screenshot({ path: 'test-results/plane-blocked.png' });
  // Its price on an axis: the shaded region is there, far from the last bar.
  await side.getByRole('combobox', { name: 'Across' }).selectOption('close');
  await expect(chart.locator('[data-region] rect')).not.toHaveCount(0);

  await expect(side).toContainText('20/11/2026');
  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  const bar = page.getByRole('toolbar', { name: 'Bar replay' });
  await bar.getByRole('button', { name: /^Start date/ }).click();
  const calendar = page.getByRole('dialog', { name: 'Start date' });
  await calendar.getByRole('combobox', { name: 'Year' }).selectOption('2024');
  await calendar.getByRole('combobox', { name: 'Month' }).selectOption('Jan');
  await calendar.getByRole('button', { name: '02/01/2024' }).click();
  await expect(side).toContainText('02/01/2024 ·');
  // Steps faster than the answers: the plane still ends at the cursor's bar.
  for (let i = 0; i < 5; i += 1) await bar.getByRole('button', { name: 'Next bar' }).click();
  await expect(side).toContainText('09/01/2024 ·');
  await page.screenshot({ path: 'test-results/plane-replay.png' });
});
