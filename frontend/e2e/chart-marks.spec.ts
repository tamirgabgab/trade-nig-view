import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// The calendar's events on the chart (LP2, ADR 0150), on the e2e fixtures: AAPL's bars end on
// 20/11/2026; the next events are the NYSE's half day of 27/11/2026 and Yahoo's earnings date of
// 28/01/2027 (e2e/data/calendar). The page's clock is fixed on 16/11/2026.

const legend = (page: Page) => page.getByLabel('Price legend');

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date('2026-11-16T15:00:00Z'));
  await freshStart(page);
  await expect(legend(page)).toContainText('Apple Inc.');
});

test('the next event past the last bar is a chip by the legend; Settings › Chart chooses them', async ({
  page,
}) => {
  // The NYSE's half day after Thanksgiving comes first.
  const half = legend(page).getByText('Half day in 11 days');
  await expect(half).toBeVisible();
  await expect(half).toHaveAttribute('title', 'Half day on 27/11/2026');

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Chart' }).click();
  const markers = dialog.getByRole('group', { name: 'Markers on the bars' });
  await expect(markers.getByRole('checkbox', { name: 'Earnings (E)' })).toBeChecked();
  await expect(
    markers.getByRole('checkbox', { name: 'The paper accounts’ entries and exits' }),
  ).not.toBeChecked();
  // Without the half days: Yahoo's earnings date, marked unofficial.
  await markers.getByRole('checkbox', { name: 'Half days (H)' }).uncheck();
  const earnings = legend(page).getByText('Earnings in 73 days');
  await expect(earnings).toBeVisible();
  await expect(earnings).toHaveAttribute(
    'title',
    'Earnings on 28/01/2027 (Yahoo, unofficial, may move)',
  );
  await markers.getByRole('checkbox', { name: 'Earnings (E)' }).uncheck();
  await expect(earnings).toHaveCount(0);
});

test('the Object tree hides and shows the marker groups', async ({ page }) => {
  await page.getByRole('button', { name: 'Show object tree' }).click();
  const objects = page.getByRole('region', { name: 'Object tree' });
  const hide = objects.getByRole('button', { name: 'Hide Calendar events (E, D, S, H)' });
  await hide.click();
  await expect(legend(page).getByText('Half day in 11 days')).toHaveCount(0);
  await objects.getByRole('button', { name: 'Show Calendar events (E, D, S, H)' }).click();
  await expect(legend(page).getByText('Half day in 11 days')).toBeVisible();
  await expect(objects.getByRole('button', { name: 'Hide Journal trades' })).toBeVisible();
  await expect(objects.getByRole('button', { name: 'Hide Paper account trades' })).toBeVisible();
});
