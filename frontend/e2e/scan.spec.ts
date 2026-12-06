import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// DT6/DT7 (ADR 0127). The e2e backend is offline, so the scan's rows have whatever state the
// fixtures give at the real clock; the tab, its wording and the alert kinds are what is checked.
test('DT6: the Scan tab scans the open watchlist and says what a row is', async ({ page }) => {
  await freshStart(page);
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show scan' })
    .click();
  const results = page.getByRole('region', { name: 'Scan results' });
  await expect(results).toContainText('-minute range on 5m bars, as of');
  await expect(
    page.getByText('A row matched a rule; it is not a buy and not advice.'),
  ).toBeVisible();
  await expect(page.getByText(/Today's listed symbols only/)).toBeVisible();
  await page.getByRole('combobox', { name: 'Side' }).selectOption('both');
  await page.getByRole('button', { name: 'Scan now' }).click();
  await expect(results.getByRole('table')).toContainText('↓'); // the short rows too
  await page.screenshot({ path: 'test-results/scan.png' });
});

test('DT7: a time-of-day alert from the dialog, dated, shows its day in the Alerts tab', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await page.keyboard.press('Alt+A');
  const dialog = page.getByRole('dialog', { name: 'Create alert on AAPL' });
  await dialog.getByLabel('Watch').selectOption('time');
  await dialog.getByLabel('At (exchange clock)').fill('10:00');
  await expect(dialog.getByRole('checkbox', { name: /Before the close/ })).not.toBeChecked();
  await dialog.getByLabel(/Only on/).fill('2030-01-02');
  await dialog.getByRole('button', { name: 'Create alert' }).click();
  await expect(
    page.getByRole('status').filter({ hasText: 'Created alert: AAPL at 10:00' }),
  ).toBeVisible();
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show alerts' })
    .click();
  const list = page.getByRole('region', { name: 'Your alerts' });
  await expect(list).toContainText('Active · only once · on 2030-01-02');
  // The e2e backend is shared: the alert goes, as alerts.spec.ts's does.
  await list.getByRole('button', { name: 'Delete AAPL at 10:00' }).click();
  await expect(list.getByRole('button', { name: 'Create alert' })).toBeVisible();
});
