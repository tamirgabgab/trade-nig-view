/**
 * Settings › Calculations and Backtests (DEF6, ADR 0131): a change applies to the runs asked after
 * it and `app.db` keeps it; a run on screen keeps the values it was computed with, and a new one
 * names them; the Strategy form follows Settings › Backtests until a cost is typed; the sections
 * fit a phone at Comfortable and 140% text.
 */
import { expect, test, type Locator, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

async function section(page: Page, name: string) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name }).click();
  return dialog;
}

interface Doc {
  revision: number;
  settings: {
    calculations: { risk_free_pct: number; sigma: string; holdout_pct: number };
    backtests: { capital: number; slippage_bps: number };
  };
}

const saved = async (page: Page) => (await (await page.request.get('/api/settings')).json()) as Doc;

/** The strategy's Sharpe on the results panel's Performance tab. */
async function sharpe(page: Page): Promise<Locator> {
  const panel = page.getByRole('region', { name: 'Results panel' });
  await panel.getByRole('tab', { name: 'Performance' }).click({ timeout: 30_000 });
  const row = panel.getByRole('table', { name: 'Performance' }).getByRole('row', {
    name: /^Sharpe/,
  });
  return row.getByRole('cell').first();
}

const COMPUTED = /computed with a risk-free rate of 4\.00% a year/;

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test.afterEach(async ({ page }) => {
  // The settings document is shared by every spec's browser: back to never saved.
  const doc = await saved(page);
  if (doc.revision > 0) {
    await page.request.delete(`/api/settings?revision=${String(doc.revision)}`);
  }
});

test('a calculation setting moves new runs only, and app.db keeps it', async ({ page }) => {
  test.setTimeout(120_000);
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const before = await sharpe(page);
  await expect(before).not.toHaveText('', { timeout: 30_000 });
  const old = await before.textContent();
  const panel = page.getByRole('region', { name: 'Results panel' });
  await expect(panel).not.toContainText('Settings › Calculations');

  const calc = await section(page, 'Calculations');
  const rate = calc.getByLabel('Risk-free rate, a year (%)');
  await rate.fill('4');
  await rate.press('Enter');
  await page.keyboard.press('Escape');
  await expect.poll(async () => (await saved(page)).settings.calculations.risk_free_pct).toBe(4);

  // The run on screen keeps its numbers; a new run is computed with the rate, and says so.
  await expect(await sharpe(page)).toHaveText(old ?? '');
  await expect(panel).not.toContainText('Settings › Calculations');
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  await panel.getByRole('tab', { name: 'Performance' }).click();
  await expect(panel).toContainText(COMPUTED, { timeout: 30_000 });
  await expect(await sharpe(page)).not.toHaveText(old ?? '');

  // A browser with nothing stored opens on the saved settings.
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  const again = await section(page, 'Calculations');
  await expect(again.getByLabel('Risk-free rate, a year (%)')).toHaveValue('4');
});

test('the Strategy form follows Settings › Backtests until a cost is typed; Reset follows again', async ({
  page,
}) => {
  const backtests = await section(page, 'Backtests');
  const capital = backtests.getByLabel('Capital');
  await capital.fill('50000');
  await capital.press('Enter');
  await page.keyboard.press('Escape');
  await expect.poll(async () => (await saved(page)).settings.backtests.capital).toBe(50_000);
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  const form = tab.getByRole('spinbutton', { name: 'Capital' });
  await expect(form).toHaveValue('50000');
  await form.fill('7000');
  await form.press('Enter');
  // Typed: a later change in Settings leaves it.
  const more = await section(page, 'Backtests');
  await more.getByLabel('Capital').fill('60000');
  await more.getByLabel('Capital').press('Enter');
  await page.keyboard.press('Escape');
  await expect(form).toHaveValue('7000');
  // Save as my default writes Settings › Backtests (one source); Reset goes back to the app's.
  await tab.getByRole('button', { name: 'Save as my default' }).click();
  await expect.poll(async () => (await saved(page)).settings.backtests.capital).toBe(7_000);
  await tab.getByRole('button', { name: 'Reset to app default' }).click();
  await expect(form).toHaveValue('100000');
  await expect.poll(async () => (await saved(page)).settings.backtests.capital).toBe(100_000);
});

test('at 375 px, Comfortable and 140% text, Calculations and Backtests fit: nothing sticks out', async ({
  page,
}) => {
  const look = await section(page, 'Appearance');
  await look.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await look.getByLabel('Text size').selectOption('1.4');
  await page.setViewportSize({ width: 375, height: 740 });
  const outside = () =>
    look.evaluate((dialog) =>
      [...dialog.querySelectorAll('select, input, button, label, p, dd')]
        .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1)
        .map((el) => `${el.tagName} ${el.textContent}`),
    );
  for (const name of ['Calculations', 'Backtests']) {
    await look.getByRole('tab', { name }).click();
    await expect(look.getByRole('tab', { name })).toHaveAttribute('aria-selected', 'true');
    await expect.poll(outside, { message: name }).toEqual([]);
  }
});
