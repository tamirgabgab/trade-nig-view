/** The shell (G1): the view switch, the chart's controls on the chart only, the learn column. */
import { expect, test, type Locator, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

test.use({ viewport: { width: 1440, height: 900 } });

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

async function box(locator: Locator) {
  const b = await locator.boundingBox();
  if (b === null) throw new Error('not laid out');
  return b;
}

async function openLearnPage(page: Page) {
  await page.getByRole('button', { name: 'Learn pages' }).click();
  await page.keyboard.type('Simple Moving Average');
  await page.keyboard.press('Enter');
  const drawer = page.getByRole('complementary', { name: /Simple Moving Average/ });
  await expect(drawer).toBeVisible();
  return drawer;
}

test('the view switch leads to every view and back; the chart keeps its controls', async ({
  page,
}) => {
  const views = page.getByRole('navigation', { name: 'Views' });
  const bar = page.getByRole('toolbar', { name: 'App toolbar' });
  await expect(views.getByRole('button', { name: 'Chart' })).toHaveAttribute(
    'aria-current',
    'page',
  );
  await expect(bar.getByRole('button', { name: 'Indicators' })).toBeVisible();

  await views.getByRole('button', { name: 'Sectors' }).click();
  await expect(page.getByRole('region', { name: 'Sectors', exact: true })).toBeVisible();
  await expect(bar.getByRole('button', { name: 'Indicators' })).toHaveCount(0);
  await expect(bar.getByRole('button', { name: 'Settings' })).toBeVisible();

  await views.getByRole('button', { name: 'Planner' }).click();
  await expect(page.getByRole('region', { name: 'Planner' })).toBeVisible();
  await expect(views.getByRole('button', { name: 'Planner' })).toHaveAttribute(
    'aria-current',
    'page',
  );

  await views.getByRole('button', { name: 'Chart' }).click();
  await expect(page.getByRole('region', { name: 'Planner' })).toHaveCount(0);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
  await expect(bar.getByRole('button', { name: 'Indicators' })).toBeVisible();
});

test('a learn page narrows the chart on a wide window and lies over it on a narrow one', async ({
  page,
}) => {
  const chart = page.getByRole('main', { name: 'Chart' });
  const before = await box(chart);
  const drawer = await openLearnPage(page);

  // 1440px: a column at the right edge; the chart (its price scale too) ends where it begins.
  await expect.poll(async () => (await box(chart)).width).toBeLessThan(before.width - 300);
  // The column slides in: its edge is read once it has stopped (a loaded runner caught it at 1440.7).
  await expect
    .poll(async () => {
      const b = await box(drawer);
      return b.x + b.width;
    })
    .toBeCloseTo(1440, 0);
  const column = await box(drawer);
  const narrowed = await box(chart);
  expect(narrowed.x + narrowed.width).toBeLessThanOrEqual(column.x + 1);
  // The canvas inside follows (the chart redraws to its new width).
  const canvas = await box(page.getByTestId('chart-canvas'));
  expect(canvas.x + canvas.width).toBeLessThanOrEqual(column.x + 1);

  // Closed, the chart takes its width back.
  await page.keyboard.press('Escape');
  await expect(drawer).toHaveCount(0);
  await expect.poll(async () => (await box(chart)).width).toBeCloseTo(before.width, 0);

  // Below 1024 px the drawer lies over the chart, which keeps its width.
  await page.setViewportSize({ width: 1000, height: 900 });
  // The docked watchlist turns into a closed floating one first.
  await expect(page.getByRole('region', { name: 'Watchlist' })).toHaveCount(0);
  const wide = await box(chart);
  await openLearnPage(page);
  await page.waitForTimeout(300);
  expect((await box(chart)).width).toBeCloseTo(wide.width, 0);
});

test('Settings › Storage backs app.db up now and lists the backup (M0)', async ({ page }) => {
  await page.getByRole('button', { name: 'Settings' }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Storage' }).click();
  await expect(dialog.getByText(/^0 backups in/)).toBeVisible();
  await expect(dialog.getByText('none yet')).toHaveCount(2);
  await dialog.getByRole('button', { name: 'Back up now' }).click();
  await expect(dialog.getByText(/^1 backup in/)).toBeVisible();
  await expect(dialog.getByText('none yet')).toHaveCount(1); // bars.db: weekly, by the backend
  await expect(dialog.getByRole('alert')).toHaveCount(0);
});

test('Save as my default on Risk is kept in app.db and listed in Settings (DEF0)', async ({
  page,
}) => {
  const rail = page.getByRole('toolbar', { name: 'Sidebar widgets' });
  await rail.getByRole('button', { name: 'Show risk', exact: true }).click();
  const side = page
    .getByRole('complementary', { name: 'Watchlist and details' })
    .getByRole('combobox', { name: 'Side' });
  await side.selectOption('short');
  await page.getByRole('button', { name: 'Save as my default' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Saved as my default' })).toBeVisible();
  // Saved to the settings document, so a browser with nothing stored opens on it.
  await expect
    .poll(async () => {
      const doc = (await (await page.request.get('/api/settings')).json()) as {
        settings: { my_defaults: { risk: { side: string } | null } };
      };
      return doc.settings.my_defaults.risk?.side;
    })
    .toBe('short');
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  await rail.getByRole('button', { name: 'Show risk', exact: true }).click();
  await expect(side).toHaveValue('short');

  await page.getByRole('button', { name: 'Settings' }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'My defaults' }).click();
  await expect(dialog.getByRole('combobox', { name: 'Side' })).toHaveValue('short');
});
