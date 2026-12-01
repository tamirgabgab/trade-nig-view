import { expect, test } from '@playwright/test';

import { freshStart, openDetails } from './fixtures.ts';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('gaps, previous-week levels and pivots from the Structure menu; Data window and Gaps tabs', async ({
  page,
}) => {
  const structure = page.getByRole('button', { name: 'Structure', exact: true });
  await structure.click();
  await page.getByRole('menuitemcheckbox', { name: 'Gaps' }).click();
  await structure.click();
  await page.getByRole('menuitemcheckbox', { name: 'Previous week high, low, close' }).click();
  await structure.click();
  await page.getByRole('menuitemcheckbox', { name: 'Pivot points high/low' }).click();
  const legend = page.getByLabel('Price legend');
  await expect(legend).toContainText('Prev HLC');
  await expect(legend).toContainText('Pivots');

  // The Gaps tab lists the chart's gaps; a click scrolls the chart to one.
  await page.getByRole('button', { name: 'Show gaps' }).click();
  const gaps = page.getByRole('region', { name: 'Gaps' });
  await expect(gaps.getByRole('list', { name: 'Gaps' }).getByRole('button').first()).toBeVisible();
  await page.screenshot({ path: 'test-results/structure.png' });
  await gaps.getByRole('list', { name: 'Gaps' }).getByRole('button').last().click();

  // The Data window shows the bar under the crosshair, with the indicator values.
  await page.getByRole('button', { name: 'Show data window' }).click();
  const data = page.getByRole('region', { name: 'Data window' });
  await expect(data).toContainText('Close');
  await expect(data).toContainText('Prev high');
  const date = data.locator('p').first();
  const before = await date.innerText();
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await page.mouse.move(box.x + 300, box.y + 200);
  await expect(date).not.toHaveText(before);
  // The legend and the Data window show the same bar's close.
  await expect(data).toContainText(await legend.locator('[data-field="C"]').innerText());
  await page.screenshot({ path: 'test-results/data-window.png' });
});

test('forecast: the next bars on the chart and the Forecast tab with its validation', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Structure', exact: true }).click();
  await page.getByRole('menuitemcheckbox', { name: 'Forecast (next bars)' }).click();
  await page.getByRole('button', { name: 'Show forecast' }).click();
  await expect(page.getByRole('region', { name: 'Headline' })).toContainText(
    'median close in 5 bars',
    {
      timeout: 30_000,
    },
  );
  await openDetails(page);
  const perBar = page.getByRole('table', { name: 'Forecast per bar ahead' });
  await expect(perBar.getByRole('row')).toHaveCount(6, { timeout: 30_000 }); // header + 5 bars
  const validation = page.getByRole('table', { name: 'Validation out of sample' });
  await expect(validation.getByRole('row', { name: /Naive/ })).toBeVisible();
  await expect(validation.getByRole('row', { name: /C: Ridge/ })).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: 'test-results/forecast.png' });

  // Three bars ahead: three rows.
  await page.getByLabel('Bars ahead').first().selectOption('3');
  await expect(perBar.getByRole('row')).toHaveCount(4, { timeout: 30_000 });
});

test('the Forecasting OHLC learn page runs the forecast on a random stock', async ({ page }) => {
  await page.getByRole('button', { name: 'Learn pages' }).click();
  await page.keyboard.type('Forecasting');
  await page.keyboard.press('Enter');
  const drawer = page.getByRole('complementary', { name: 'Forecasting OHLC' });
  const lab = drawer.getByRole('region', { name: 'Forecast lab' });
  await lab.scrollIntoViewIfNeeded();
  await expect(lab.getByRole('img', { name: /forecast of the next 5/ })).toBeVisible({
    timeout: 60_000,
  });
  await expect(
    lab.getByRole('table', { name: 'Forecast per bar ahead' }).getByRole('row'),
  ).toHaveCount(6);
  await expect(lab.getByRole('table', { name: 'Validation out of sample' })).toBeVisible();
});

test('volatility: the cone, the squeeze and the estimators in the Volatility tab', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Show volatility' }).click();
  await expect(page.getByRole('meter')).toBeVisible({ timeout: 30_000 });
  await openDetails(page);
  const perHorizon = page.getByRole('table', { name: 'Volatility per horizon' });
  // header + week, month, quarter, half year, year
  await expect(perHorizon.getByRole('row')).toHaveCount(6, { timeout: 30_000 });
  await expect(page.getByRole('img', { name: /Volatility cone of AAPL, % \/ year/ })).toBeVisible();
  await expect(page.getByRole('table', { name: 'Squeeze statistics' })).toBeVisible();
  const scores = page.getByRole('table', { name: 'Estimator scores' });
  await expect(scores.getByRole('row', { name: /Yang-Zhang/ })).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: 'test-results/volatility.png' });

  // Per-bar units: the same cone, other numbers; the setting survives a reload.
  const monthNow = perHorizon.getByRole('row', { name: /Month/ }).getByRole('cell').first();
  const yearly = Number(await monthNow.textContent());
  await page.getByLabel('Units').selectOption('bar');
  await expect(page.getByRole('img', { name: /% \/ bar/ })).toBeVisible();
  const perBar = Number(await monthNow.textContent());
  expect(yearly / perBar).toBeGreaterThan(14);
  expect(yearly / perBar).toBeLessThan(17);
  await page.reload();
  await page.getByRole('button', { name: 'Show volatility' }).click();
  await expect(page.getByLabel('Units')).toHaveValue('bar');
});

test('the Historical Volatility page runs the cone on a random stock', async ({ page }) => {
  await page.getByRole('button', { name: 'Learn pages' }).click();
  await page.keyboard.type('Historical Volatility');
  await page.keyboard.press('Enter');
  const drawer = page.getByRole('complementary', { name: /Historical Volatility/ });
  const lab = drawer.getByRole('region', { name: 'Volatility lab' });
  await lab.scrollIntoViewIfNeeded();
  await expect(lab.getByRole('img', { name: /Volatility cone of accumulation/ })).toBeVisible({
    timeout: 60_000,
  });
  await expect(lab.getByRole('table', { name: 'Squeeze statistics' })).toBeVisible();
});

test('risk: VaR and ES by method with the backtests in the Risk tab', async ({ page }) => {
  await page.getByRole('button', { name: 'Show risk' }).click();
  await expect(page.getByRole('region', { name: 'Headline' })).toContainText(
    /Backtest: (not )?rejected/,
    {
      timeout: 30_000,
    },
  );
  await openDetails(page);
  const table = page.getByRole('table', { name: 'VaR and ES by method' });
  await expect(table.getByRole('row', { name: /Historical \(FHS\)/ })).toContainText('%', {
    timeout: 30_000,
  });
  await expect(table.getByRole('columnheader', { name: 'ES', exact: true })).toBeVisible();
  const backtests = page.getByRole('table', { name: 'VaR backtests' });
  await expect(backtests.getByRole('row', { name: /Extreme value/ })).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: 'test-results/risk.png' });
  // The short side and another level: the same table, other numbers.
  const before = await table.textContent();
  const panel = page.getByRole('region', { name: 'Risk', exact: true });
  await panel.getByRole('combobox', { name: 'Side' }).selectOption('short');
  await panel.getByRole('combobox', { name: 'Confidence' }).selectOption('0.9');
  await expect(table).not.toHaveText(before ?? '');
});

test('the Value at Risk page backtests the methods on a random stock', async ({ page }) => {
  await page.getByRole('button', { name: 'Learn pages' }).click();
  await page.keyboard.type('Value at Risk');
  await page.keyboard.press('Enter');
  const drawer = page.getByRole('complementary', { name: /VaR Bands/ });
  const lab = drawer.getByRole('region', { name: 'Risk lab' });
  await lab.scrollIntoViewIfNeeded();
  await expect(lab.getByRole('table', { name: 'VaR backtests' })).toBeVisible({ timeout: 60_000 });
});

test('regime: the test, Hurst, the map and the rules in the Regime tab; the tint on the chart', async ({
  page,
}) => {
  // The tint and the two panes from the indicators dialog.
  for (const name of ['Market Regime', 'Variance Ratio', 'Hurst Exponent']) {
    await page.getByTestId('chart-canvas').click();
    await page.keyboard.press('/');
    await page.keyboard.type(name);
    const dialog = page.getByRole('dialog', { name: 'Indicators' });
    await expect(dialog.getByRole('option').first()).toContainText(name);
    await page.keyboard.press('Enter');
    await expect(dialog).toBeHidden();
  }
  await page.getByRole('button', { name: 'Show regime' }).click();
  await expect(page.getByRole('region', { name: 'Headline' })).toContainText(/p = 0\.\d{3}/, {
    timeout: 30_000,
  });
  await openDetails(page);
  const verdict = page.getByRole('region', { name: 'Verdict' });
  await expect(verdict).toContainText(/bootstrap p = /, { timeout: 30_000 });
  await expect(page.getByRole('table', { name: 'Variance ratios' }).getByRole('row')).toHaveCount(
    5,
  );
  await expect(page.getByRole('table', { name: 'Regime map' })).toContainText('(now)');
  await expect(
    page.getByRole('table', { name: 'Rule edge by regime' }).getByRole('row', { name: /RSI/ }),
  ).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: 'test-results/regime.png' });
});

test('the Market regime page tests the regimes scenario', async ({ page }) => {
  await page.getByRole('button', { name: 'Learn pages' }).click();
  await page.keyboard.type('Market regime');
  await page.keyboard.press('Enter');
  const drawer = page.getByRole('complementary', { name: /Variance Ratio/ });
  const lab = drawer.getByRole('region', { name: 'Regime lab' });
  await lab.scrollIntoViewIfNeeded();
  await expect(lab.getByRole('region', { name: 'Verdict' })).toContainText('Mean-reverting', {
    timeout: 60_000,
  });
});

test('forecast vs actual: from a past bar by the context menu, with the calibration charts', async ({
  page,
}) => {
  // Right-click a bar in the middle of the chart: the forecast is made there, the tab opens.
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await page.mouse.click(box.x + box.width * 0.5, box.y + 150, { button: 'right' });
  await page.getByRole('menuitem', { name: 'Forecast from this bar' }).click();
  const panel = page.getByRole('complementary', { name: 'Watchlist and details' });
  await expect(panel).toContainText('From a past bar:');
  const vs = page.getByRole('table', { name: 'Forecast vs actual' });
  await expect(vs.getByRole('row')).toHaveCount(6, { timeout: 30_000 }); // header + 5 bars
  await expect(page.getByRole('status').filter({ hasText: /^5 of 5 bars:/ })).toBeVisible();
  await expect(page.getByRole('img', { name: /with the 5 actual closes/ })).toBeVisible();
  // The comparison asked for is above the card's details; the calibration is in them.
  await openDetails(page);
  await expect(page.getByRole('img', { name: /PIT histogram/ })).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: 'test-results/forecast-vs-actual.png' });

  // Back to the last bar: no actual bars to compare with.
  await panel.getByRole('button', { name: 'Back to the last bar' }).click();
  await expect(vs).toHaveCount(0, { timeout: 30_000 });
  await expect(panel).toContainText('Forecast from this bar');
});

test('U3: compare two symbols, the forecast tooltip and click, Go to date, palette tabs', async ({
  page,
}) => {
  // Compare: two symbols as % lines, listed under the legend, saved, removable.
  for (const symbol of ['SPY', 'MSFT']) {
    await page.getByRole('button', { name: 'Compare with another symbol' }).click();
    await page.keyboard.type(symbol);
    await page.keyboard.press('Enter');
  }
  const compared = page.getByRole('list', { name: 'Compared symbols' });
  await expect(compared.getByRole('listitem')).toHaveCount(2);
  await expect(page.getByRole('button', { name: 'Percent scale' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await page.reload();
  await expect(compared.getByRole('listitem')).toHaveCount(2);
  await compared.getByRole('button', { name: 'Remove MSFT from the comparison' }).click();
  await expect(compared.getByRole('listitem')).toHaveCount(1);

  // The forecast: hovering a forecast candle shows its ranges; a click on the fan opens the tab.
  const forecastIn = page.waitForResponse((r) => r.url().includes('/api/forecast'), {
    timeout: 30_000,
  });
  await page.getByRole('button', { name: 'Structure', exact: true }).click();
  await page.getByRole('menuitemcheckbox', { name: 'Forecast (next bars)' }).click();
  await forecastIn;
  await page.waitForTimeout(300); // drawn on the next frame
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const tooltip = page.getByRole('tooltip').filter({ hasText: 'Forecast +' });
  // Sweep right of the last bar until a forecast candle is under the pointer (from off the chart:
  // the menu item just clicked may lie over the fan).
  await page.mouse.move(0, 0);
  await expect(tooltip).toBeHidden();
  let column = 0;
  for (let x = 0.7; x < 0.98 && !(await tooltip.isVisible()); x += 0.01) {
    column = box.x + box.width * x;
    await page.mouse.move(column, box.y + box.height * 0.5);
  }
  await expect(tooltip).toContainText('Median close');
  await expect(tooltip).toContainText('P(up)');
  // A click inside the fan (down that column) opens the Forecast tab, on its card.
  const forecastTab = page
    .getByRole('region', { name: 'Headline' })
    .filter({ hasText: 'median close' });
  for (let y = 0.1; y < 0.9 && !(await forecastTab.isVisible()); y += 0.04) {
    await page.mouse.click(column, box.y + box.height * y);
  }
  await expect(forecastTab).toBeVisible();

  // Ctrl+K opens any side tab.
  await page.keyboard.press('Escape');
  await page.mouse.move(0, 0);
  await page.keyboard.press('Control+k');
  await page.keyboard.type('regime');
  await page.getByRole('option', { name: /Show regime/ }).click();
  await expect(page.getByRole('region', { name: 'Regime' }).first()).toBeVisible();

  // Go to date: the bottom bar's calendar.
  await page.getByRole('button', { name: 'Go to date' }).click();
  await expect(page.getByRole('dialog', { name: 'Go to date' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog', { name: 'Go to date' })).toHaveCount(0);
});
