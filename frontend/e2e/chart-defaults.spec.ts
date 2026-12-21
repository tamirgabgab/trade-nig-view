/**
 * Settings › Chart and the default chart (DEF4, ADR 0124): Save as default chart from the chart's
 * menu, a new chart of the grid opens with it while an open chart stays, `app.db` keeps it for a
 * browser with nothing stored, and Reset default chart comes with Undo.
 */
import { expect, test, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

const chart = (page: Page, n: number) =>
  page.getByRole('group', { name: new RegExp(`^Chart ${String(n)}: `) });
const legend = (page: Page, n: number) => chart(page, n).getByLabel('Price legend');

async function settingsChart(page: Page) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Chart' }).click();
  return dialog;
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test('a new chart of the grid opens with the default chart; an open chart stays; app.db keeps it', async ({
  page,
}) => {
  // The chart as it will open: weekly, with an SMA.
  await page
    .getByRole('group', { name: 'Interval' })
    .getByRole('button', { name: '1 week' })
    .click();
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  await page.keyboard.type('SMA');
  // Enter picks the first option: wait for the filtered list (it lags on a busy machine).
  await expect(
    page.getByRole('dialog', { name: 'Indicators' }).getByRole('option').first(),
  ).toContainText('Simple Moving Average');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog', { name: 'Indicators' })).toBeHidden();
  await page.getByTestId('chart-canvas').click({ button: 'right', position: { x: 300, y: 200 } });
  await page.getByRole('menuitem', { name: 'Save as default chart' }).click();
  await expect(
    page.getByRole('status').filter({ hasText: 'Saved as the default chart' }),
  ).toBeVisible();

  // Back to daily: the open chart is not the default chart any more.
  await page
    .getByRole('group', { name: 'Interval' })
    .getByRole('button', { name: '1 day' })
    .click();
  await page.getByRole('button', { name: 'Chart grid: One chart' }).click();
  await page.getByRole('menuitemradio', { name: 'Two charts side by side' }).click();
  await expect(legend(page, 1)).toContainText('AAPL · 1D');
  // Chart 2 is new: the default chart's interval and its SMA, on the active chart's symbol.
  await expect(legend(page, 2)).toContainText('AAPL · 1W');
  // Half the window: a small chart, its indicators folded into one button.
  await legend(page, 2).getByRole('button', { name: '1 indicator' }).click();
  await expect(chart(page, 2).getByText(/^SMA/)).toBeVisible();
  // The open chart stays as it was: daily, its own SMA.
  await expect(legend(page, 1).getByRole('button', { name: '1 indicator' })).toBeVisible();

  await expect
    .poll(async () => {
      const doc = (await (await page.request.get('/api/settings')).json()) as {
        settings: {
          chart: { default_chart: { interval: string; indicators: { id: string }[] } | null };
        };
      };
      // The save reaches app.db a moment after its message: null until then (keep polling).
      const dc = doc.settings.chart.default_chart;
      return dc === null ? null : [dc.interval, dc.indicators.map((i) => i.id)];
    })
    .toEqual(['1W', ['sma']]);
  // A browser with nothing stored still has it.
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  const dialog = await settingsChart(page);
  await expect(dialog.getByRole('combobox', { name: 'Default chart interval' })).toHaveValue('1W');

  // Reset default chart, then Undo in the message (under the dialog: closed first).
  await dialog.getByRole('button', { name: 'Reset default chart' }).click();
  await expect(dialog.getByText(/^No default chart/)).toBeVisible();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await page
    .getByRole('status')
    .filter({ hasText: 'The default chart is back' })
    .getByRole('button', { name: 'Undo' })
    .click();
  const again = await settingsChart(page);
  await expect(again.getByRole('combobox', { name: 'Default chart interval' })).toHaveValue('1W');
});

test('the look: a change reaches app.db at once and survives a cleared browser', async ({
  page,
}) => {
  const dialog = await settingsChart(page);
  await dialog.getByRole('combobox', { name: 'Grid lines' }).selectOption('horizontal');
  await dialog.getByRole('combobox', { name: 'Legend values' }).selectOption('change');
  await dialog.getByRole('checkbox', { name: /Countdown/ }).check();
  await page.keyboard.press('Escape');
  // Change only: the legend has no O H L C.
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toHaveCount(0);
  await expect
    .poll(async () => {
      const doc = (await (await page.request.get('/api/settings')).json()) as {
        settings: { chart: { grid: string; legend: string; countdown: boolean } };
      };
      const c = doc.settings.chart;
      return [c.grid, c.legend, c.countdown];
    })
    .toEqual(['horizontal', 'change', true]);
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  const again = await settingsChart(page);
  await expect(again.getByRole('combobox', { name: 'Grid lines' })).toHaveValue('horizontal');
  await expect(again.getByRole('checkbox', { name: /Countdown/ })).toBeChecked();
});

test('at 375 px, Comfortable and 140% text, Settings › Chart fits: nothing sticks out sideways', async ({
  page,
}) => {
  const dialog = await settingsChart(page);
  await dialog.getByRole('button', { name: 'Save as default chart' }).click();
  await dialog.getByRole('tab', { name: 'Appearance' }).click();
  await dialog.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await dialog.getByLabel('Text size').selectOption('1.4');
  await page.setViewportSize({ width: 375, height: 740 });
  await dialog.getByRole('tab', { name: 'Chart' }).click();
  await expect(dialog.getByRole('combobox', { name: 'Default chart interval' })).toBeVisible();
  await expect
    .poll(() =>
      dialog.evaluate((el) =>
        [...el.querySelectorAll('select, input, button, label, p, li')]
          .filter((e) => e.getBoundingClientRect().right > window.innerWidth + 1)
          .map((e) => `${e.tagName} ${e.textContent}`),
      ),
    )
    .toEqual([]);
});
