import { expect, test, type Page } from '@playwright/test';

import {
  adjusted,
  crosshairTo,
  dailyRows,
  freshStart,
  openTab,
  percentText,
  reload,
  shown,
} from './fixtures.ts';

// WV2 (ADR 0260): an earlier period of the symbol drawn over its chart.

const legend = (page: Page) => page.getByRole('list', { name: 'Earlier periods' });
const loaded = (page: Page) =>
  expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();

test('a year over this one, from the + button; it is kept, and taken off', async ({ page }) => {
  await freshStart(page);
  await loaded(page);
  await page.getByRole('button', { name: 'Compare with another symbol' }).click();
  await page.getByRole('button', { name: 'An earlier period of AAPL…' }).click();
  const dialog = page.getByRole('dialog', { name: 'An earlier period over AAPL' });
  await expect(dialog.getByRole('combobox', { name: 'Period' })).toHaveValue('2025');
  await dialog.getByRole('button', { name: 'Draw the period' }).click();
  await expect(dialog).toBeHidden();
  // Against the source CSV: the nth session of 2025 stands on the nth of 2026.
  const rows = dailyRows('AAPL.csv').map((row) => ({ date: row.date, close: adjusted(row).close }));
  const first = (day: string) => rows.findIndex((row) => row.date >= day);
  const [then, now, last] = [first('2025-01-01'), first('2026-01-01'), rows.length - 1];
  const old = then + last - now;
  const since = (from: number, to: number) =>
    percentText((rows[to]?.close ?? 0) / (rows[from]?.close ?? 0) - 1);
  await expect(legend(page)).toHaveText(
    `2025${shown(rows[old]?.date ?? '')} ${since(then, old)}, now ${since(now, last)}`,
  );
  await crosshairTo(page, 300, 300);
  await expect(legend(page)).toContainText(/2025 [+−]\d+\.\d\d%, now/);

  await reload(page);
  await expect(legend(page)).toContainText('2025');
  await legend(page).getByRole('button', { name: 'Remove the period 2025' }).click();
  await expect(legend(page)).toBeHidden();
});

test('A over B from the Data window, two at most', async ({ page }) => {
  await freshStart(page);
  await loaded(page);
  await openTab(page, 'Data window');
  await page.getByRole('button', { name: 'Place cursors A and B' }).click();
  const draw = page.getByRole('button', { name: 'Draw A over B' });
  await draw.click();
  await expect(legend(page).getByRole('listitem')).toHaveCount(1);
  await draw.click();
  await expect(draw).toBeDisabled();
  await expect(legend(page).getByRole('listitem')).toHaveCount(2);
});
