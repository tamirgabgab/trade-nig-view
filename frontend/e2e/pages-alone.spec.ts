import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

/** DH2 (ADR 0292): a page opened first does not load the chart under it; the chart comes with its
 *  first visit, or with the first thing on a page that needs its bars, and then stays. */

/** Opens `address` as a window opened on it, and gives the paths it asks of the server. */
async function openAt(page: Page, address: string): Promise<string[]> {
  await page.goto('about:blank');
  const asked: string[] = [];
  page.on('request', (r) => {
    const { pathname } = new URL(r.url());
    if (pathname.startsWith('/api/')) asked.push(pathname);
  });
  await page.goto(`/${address}`);
  await page.waitForLoadState('networkidle');
  return asked;
}
const ofBars = (asked: string[]) => asked.filter((path) => path.startsWith('/api/bars'));

const PAGES = 'calendar planner portfolio screener today markets board wall sectors agents'.split(
  ' ',
);
const charts = (page: Page) => page.locator('#chart-main canvas');

async function runCommand(page: Page, name: string): Promise<void> {
  await page.keyboard.press('Control+k');
  await page.keyboard.type(name);
  await page.getByRole('option', { name }).first().click();
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
});

test('no page loads the chart’s bars under it', async ({ page }) => {
  test.setTimeout(90_000);
  for (const view of PAGES) {
    expect(ofBars(await openAt(page, `#/${view}`)), view).toEqual([]);
    await expect(charts(page), view).toHaveCount(0);
  }
});

test('the chart comes with its first visit, and then stays as it was left', async ({ page }) => {
  const asked = await openAt(page, '#/calendar');
  // A learn page is read over a page, with no chart.
  await runCommand(page, 'Learn: Simple Moving Average');
  await expect(page.getByRole('complementary', { name: 'Simple Moving Average' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(charts(page)).toHaveCount(0);

  await page.keyboard.press('Alt+Shift+1');
  await expect(page.getByLabel('Price legend')).toContainText(/\d\.\d\d/);
  await expect(page.getByRole('toolbar', { name: 'Sidebar widgets' })).toBeVisible();
  await page.waitForLoadState('networkidle');
  await charts(page)
    .first()
    .evaluate((canvas) => {
      canvas.dataset['same'] = 'yes';
    });
  const once = ofBars(asked).length;
  expect(once).toBeGreaterThan(0);

  await runCommand(page, 'Open calendar');
  await expect(page.getByRole('region', { name: 'Calendar', exact: true })).toBeVisible();
  await runCommand(page, 'Go to chart');
  await expect(charts(page).first()).toHaveAttribute('data-same', 'yes');
  expect(ofBars(asked)).toHaveLength(once);
});

test('what needs the chart’s bars on a page loads them', async ({ page }) => {
  await openAt(page, '#/calendar');
  const download = page.waitForEvent('download');
  await runCommand(page, 'Download CSV: bars');
  expect((await download).suggestedFilename()).toMatch(/^AAPL.*\.csv$/);

  await openAt(page, '#/calendar');
  await runCommand(page, 'Create alert…');
  const alert = page.getByRole('dialog', { name: /Create alert/ });
  await expect(alert.getByRole('spinbutton', { name: 'Level' })).toHaveValue(/^\d+\.\d\d$/);
  await page.keyboard.press('Escape');

  await openAt(page, '#/calendar');
  await runCommand(page, 'Draw an earlier period');
  const period = page.getByRole('dialog', { name: /earlier period/ });
  await expect(period.getByRole('combobox', { name: 'Period' })).toHaveValue('2025');

  await openAt(page, '#/calendar');
  await runCommand(page, 'Place the cursors');
  await expect(page.getByText(/^A$/).first()).toBeVisible();
});
