import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  // The runs other tests saved: none here.
  const runs = (await (await page.request.get('/api/backtest/runs')).json()) as { id: number }[];
  for (const run of runs) await page.request.delete(`/api/backtest/runs/${String(run.id)}`);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('XY2 and XY3: every run saved, kept, reopened, two compared, one printed on A4', async ({
  page,
}) => {
  test.setTimeout(120_000);
  // The print dialog is the browser's: here it only counts, and closes when told.
  await page.addInitScript(() => {
    const w = window as unknown as { printed: number };
    w.printed = 0;
    window.print = () => {
      w.printed += 1;
    };
  });
  await page.reload();
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  const capital = tab.getByRole('spinbutton', { name: 'Capital' });
  await capital.fill('40000');
  await capital.press('Enter');
  const runs = tab.getByRole('table', { name: 'Saved runs' });
  const rows = runs.getByRole('row');
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  await expect(rows).toHaveCount(2, { timeout: 30_000 });
  await capital.fill('80000');
  await capital.press('Enter');
  await tab.getByRole('button', { name: 'Run backtest' }).click();

  // Both runs are listed, the newest first (no kept run yet).
  await expect(rows).toHaveCount(3, { timeout: 30_000 });
  await expect(rows.nth(1)).toContainText('Example: MA 20/50 cross');
  await runs.getByRole('checkbox').nth(0).check();
  await runs.getByRole('checkbox').nth(1).check();
  await tab.getByRole('button', { name: 'Compare' }).click();
  const panel = page.getByRole('region', { name: 'Results panel' });
  await expect(panel.getByRole('tab', { name: 'Compare' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(panel.getByRole('table', { name: 'Settings that differ' })).toContainText(
    /settings\.capital80,000\.0040,000\.00/,
  );
  await expect(panel.getByRole('img', { name: /^Cumulative return from/ })).toBeVisible();
  await page.screenshot({ path: 'test-results/saved-runs-compare.png' });

  // Keep the older one under a name: it moves to the top, kept.
  await rows.nth(2).getByRole('button', { name: 'Keep' }).click();
  const name = runs.getByRole('textbox', { name: 'Run name' });
  await name.fill('Forty thousand');
  await name.press('Enter');
  await expect(rows.nth(1)).toContainText('Forty thousand · AAPL 1D · kept');

  // Reopen it: as it was saved, never run again.
  await rows.nth(1).getByRole('button', { name: /^Open/ }).click();
  await expect(panel).toContainText('Saved run · AAPL · 1D');

  // XY3: its one-page report, dark on white, A4, at most two pages.
  await panel.getByRole('button', { name: 'Print report' }).click();
  const report = page.getByRole('article', { name: 'Backtest report' });
  await expect(report).toBeAttached();
  await expect
    .poll(() => page.evaluate(() => (window as unknown as { printed: number }).printed))
    .toBe(1);
  await expect(report.getByRole('heading', { level: 1 })).toHaveText('Forty thousand · AAPL · 1D');
  await expect(report).toContainText('capital 40,000.00');
  await expect(report.getByRole('table', { name: 'Performance' })).toBeAttached();
  await expect(
    report.getByRole('table', { name: 'Trades', exact: true }).getByRole('row'),
  ).toHaveCount(11);
  await page.emulateMedia({ media: 'print' });
  await expect(report).toBeVisible();
  await expect(page.getByRole('region', { name: 'Results panel' })).toBeHidden();
  const background = await report.evaluate((el) => getComputedStyle(el).backgroundColor);
  expect(background).toBe('rgb(255, 255, 255)');
  const pdf = await page.pdf({ preferCSSPageSize: true, path: 'test-results/report.pdf' });
  expect(pdf.toString('latin1')).toMatch(/MediaBox \[0 0 59\d(\.\d+)? 84\d(\.\d+)?\]/); // A4 upright
  const pages = pdf.toString('latin1').match(/\/Type\s*\/Page[^s]/g) ?? [];
  expect(pages.length).toBeGreaterThan(0);
  expect(pages.length).toBeLessThanOrEqual(2);
  await page.screenshot({ path: 'test-results/print-report.png', fullPage: true });
  await page.emulateMedia({ media: 'screen' });

  // The dialog closed: the report goes, and the app is as it was.
  await page.evaluate(() => window.dispatchEvent(new Event('afterprint')));
  await expect(report).not.toBeAttached();
  await expect(panel).toBeVisible();
});
