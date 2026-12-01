import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// G8 (ADR 0082). The e2e backend is offline: its prices never move, so a real alert never fires
// here (the backend's tests fire them); the second test answers /api/alerts itself.
test('G8: Alt+A creates a price alert at the last close; the Alerts tab pauses and deletes it', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();

  await page.keyboard.press('Alt+A');
  const dialog = page.getByRole('dialog', { name: 'Create alert on AAPL' });
  const level = await dialog.getByRole('spinbutton', { name: 'Level' }).inputValue();
  expect(Number(level)).toBeGreaterThan(0);
  await page.screenshot({ path: 'test-results/alert-dialog.png' });
  await dialog.getByRole('button', { name: 'Create alert' }).click();
  const title = `AAPL crossing ${level}`;
  await expect(page.getByRole('main', { name: 'Chart' }).getByRole('status')).toContainText(
    `Created alert: ${title}`,
  );

  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show alerts' })
    .click();
  const list = page.getByRole('region', { name: 'Your alerts' });
  await expect(list).toContainText('Active · only once');
  await list.getByRole('button', { name: `Pause ${title}` }).click();
  await expect(list).toContainText('Paused · only once');
  await page.screenshot({ path: 'test-results/alerts.png' });
  await list.getByRole('button', { name: `Delete ${title}` }).click();
  await expect(page.getByRole('main', { name: 'Chart' }).getByRole('status')).toContainText(
    `Deleted alert: ${title}`,
  );
  await expect(list.getByRole('button', { name: 'Create alert' })).toBeVisible();
});

test('G8: a new firing shows a toast and joins the log', async ({ page }) => {
  let seq = 0;
  const firing = {
    seq: 1,
    alert_id: 'x',
    symbol: 'AAPL',
    title: 'AAPL crossing 150',
    time: 1_795_532_400,
    price: 150.25,
    bar: null,
    earlier: 0,
  };
  await page.route('**/api/alerts', async (route) => {
    await route.fulfill({ json: { alerts: [], log: seq === 0 ? [] : [firing], seq } });
  });
  await freshStart(page);
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show alerts' })
    .click();
  await expect(page.getByText('No alert has fired yet.')).toBeVisible();
  seq = 1; // fired between two polls
  await expect(page.getByRole('main', { name: 'Chart' }).getByRole('status')).toContainText(
    'Alert: AAPL crossing 150',
    {
      timeout: 10_000,
    },
  );
  await expect(page.getByRole('region', { name: 'Log' })).toContainText('AAPL crossing 150');
});
