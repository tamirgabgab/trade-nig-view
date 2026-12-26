import { expect, test, type Page } from '@playwright/test';

import { adjusted, dailyRows, freshStart, price } from './fixtures.ts';

// XY5 and XY6 (ADR 0177): Ichimoku's cloud drawn ahead, Parabolic SAR's dots, the oscillators'
// panes, and the note of an indicator that reads volume on a symbol without it.

const indicators = (page: Page) => page.getByRole('list', { name: 'Indicators on the chart' });

async function addIndicator(page: Page, query: string, name: string) {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type(query);
  await expect(dialog.getByRole('option').first()).toContainText(name);
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
  await page.mouse.move(0, 0);
}

function midpoint(rows: { high: number; low: number }[], n: number): number {
  const last = rows.slice(-n);
  return (Math.max(...last.map((r) => r.high)) + Math.min(...last.map((r) => r.low))) / 2;
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');
});

test('Ichimoku: the lines on the last bar, the spans as drawn there, and SAR as dots', async ({
  page,
}) => {
  const rows = dailyRows('AAPL.csv').map(adjusted);
  await addIndicator(page, 'ichimoku', 'Ichimoku Cloud');
  const row = indicators(page).getByRole('listitem').first();
  await expect(row).toContainText('Ichimoku 9 26 52 26');
  await expect(row.locator('[data-output="tenkan"]')).toHaveText(price(midpoint(rows, 9)));
  await expect(row.locator('[data-output="kijun"]')).toHaveText(price(midpoint(rows, 26)));
  // The legend shows what is drawn on the last bar: the span computed 25 bars before it.
  const before = rows.slice(0, -25);
  await expect(row.locator('[data-output="span_b"]')).toHaveText(price(midpoint(before, 52)));
  // The lagging span is drawn 25 bars back: nothing on the last bar.
  await expect(row.locator('[data-output="chikou"]')).toHaveText('—');
  // Cloud A and B (under the bar, for rules) are not drawn nor in the legend.
  await expect(row.locator('[data-output="cloud_a"]')).toHaveCount(0);

  await addIndicator(page, 'parabolic', 'Parabolic SAR');
  await expect(indicators(page).getByRole('listitem').nth(1)).toContainText('SAR 0.02 0.02 0.2');
  await page
    .getByTestId('chart-canvas')
    .screenshot({ path: test.info().outputPath('ichimoku.png') });
});

test('the oscillators: CCI with its average, Williams %R, Aroon, ROC', async ({ page }) => {
  await addIndicator(page, 'commodity', 'Commodity Channel Index');
  const cci = page.getByRole('list', { name: 'CCI 20 5 pane' });
  await expect(cci).toBeVisible();
  await expect(cci.locator('[data-output="cci_ma"]')).not.toHaveText('—');

  await addIndicator(page, 'williams', 'Williams %R');
  const r = page.getByRole('list', { name: '%R 14 pane' });
  const value = Number(
    await r
      .locator('[data-output="percent_r"]')
      .textContent()
      .then((t) => (t ?? '').replace('−', '-')),
  );
  expect(value).toBeGreaterThanOrEqual(-100);
  expect(value).toBeLessThanOrEqual(0);

  await addIndicator(page, 'aroon', 'Aroon');
  await expect(page.getByRole('list', { name: 'Aroon 14 pane' })).toBeVisible();
  await addIndicator(page, 'rate of change', 'Rate of Change');
  await expect(page.getByRole('list', { name: 'ROC 9 pane' })).toBeVisible();
});

test('MFI on a symbol without volume says why it has no values', async ({ page }) => {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.type('spx');
  const search = page.getByRole('dialog', { name: 'Symbol search' });
  await expect(search.getByRole('option').first()).toContainText('SPX');
  await page.keyboard.press('Enter');
  await expect(page.getByLabel('Price legend')).toContainText('S&P 500 Index');
  await addIndicator(page, 'money flow', 'Money Flow Index');
  const pane = page.getByRole('list', { name: 'MFI 14 pane' });
  await expect(pane).toContainText('No volume on SPX: MFI reads volume');
});

test('Beta says why it has no line: no automatic benchmark, or one that did not load', async ({
  page,
}) => {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.type('teva');
  const search = page.getByRole('dialog', { name: 'Symbol search' });
  await expect(search.getByRole('option').first()).toContainText('TEVA.TA');
  await page.keyboard.press('Enter');
  await addIndicator(page, 'beta', 'Rolling Beta');
  const pane = page.getByRole('list', { name: /^Beta .* pane$/ });
  const note = 'No automatic benchmark for TEVA.TA: choose one';
  await expect(pane).toContainText(note);
  await pane.getByRole('button', { name: /^Edit settings: Beta/ }).click();
  await page.getByRole('combobox', { name: 'Benchmark' }).selectOption('SPY');
  await page.keyboard.press('Escape');
  await expect(pane).not.toContainText(note);
  // One the settings offer and the E2E data does not have.
  await pane.getByRole('button', { name: /^Edit settings: Beta/ }).click();
  await page.getByRole('combobox', { name: 'Benchmark' }).selectOption('QQQ');
  await page.keyboard.press('Escape');
  await expect(pane).toContainText('1D bars of QQQ could not be loaded');
});
