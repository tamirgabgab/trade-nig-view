import { expect, test, type Page } from '@playwright/test';

import { freshStart, openTab, reload } from './fixtures.ts';

// UT3 (ADR 0184): each side panel tab its own width, Widen to half the window, a second tab
// below the first with a line between them, and two columns from 600 px.

const panel = (page: Page) => page.locator('#side-panel');
const width = async (page: Page) => (await panel(page).boundingBox())?.width ?? 0;
const lowerTitle = (page: Page) => page.locator('#sidebar-below-title');
const rail = (page: Page) => page.getByRole('toolbar', { name: 'Sidebar widgets' });
/** The page itself never scrolls sideways. */
const overflow = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

test('Strategy opens wide, the others at the panel width; each keeps its own across a reload', async ({
  page,
}) => {
  await freshStart(page);
  expect(await width(page)).toBeCloseTo(320, -1);
  await openTab(page, 'Strategy');
  expect(await width(page)).toBeCloseTo(640, -1);
  await expect(page.getByRole('button', { name: 'Narrow the panel' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  // Build beside the backtest: the panel is wide enough for two columns.
  await expect(panel(page)).toHaveAttribute('data-wide', '');
  const build = await page.getByRole('heading', { name: 'Build' }).boundingBox();
  const backtest = await page.getByRole('heading', { name: 'Backtest' }).boundingBox();
  expect(backtest?.x ?? 0).toBeGreaterThan((build?.x ?? 0) + 200);

  // Desk dragged to 500 px; the watchlist keeps 320.
  await openTab(page, 'Desk');
  const handle = page.getByRole('separator', { name: 'Resize the side panel' });
  const box = await handle.boundingBox();
  if (box === null) throw new Error('no handle');
  await page.mouse.move(box.x + 3, box.y + 200);
  await page.mouse.down();
  await page.mouse.move(box.x + 3 - 180, box.y + 200, { steps: 4 });
  await page.mouse.up();
  expect(await width(page)).toBeCloseTo(500, -1);
  await openTab(page, 'Watchlist');
  expect(await width(page)).toBeCloseTo(320, -1);

  await reload(page);
  await openTab(page, 'Desk');
  expect(await width(page)).toBeCloseTo(500, -1);
  await openTab(page, 'Strategy');
  expect(await width(page)).toBeCloseTo(640, -1);
  expect(await overflow(page)).toBe(0);
});

test('a second tab below: Open below, the line, Esc, Shift+click, and a reload', async ({
  page,
}) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Open below' }).click();
  await page.getByRole('menuitemcheckbox', { name: 'Desk' }).click();
  await expect(lowerTitle(page)).toHaveText('Desk');
  // Both are open: the watchlist's button and More tabs (Desk is not pinned) say so.
  await expect(rail(page).getByRole('button', { name: 'Hide watchlist' })).toBeVisible();
  await expect(rail(page).getByRole('button', { name: 'More tabs' })).toHaveAttribute(
    'data-active',
    '',
  );

  // The line raises the lower tab; the top one keeps its room.
  const lower = page.locator('section[aria-labelledby="sidebar-below-title"]');
  const before = (await lower.boundingBox())?.height ?? 0;
  const line = page.getByRole('separator', { name: 'Resize the lower tab' });
  await line.focus();
  await page.keyboard.press('ArrowUp');
  await page.keyboard.press('ArrowUp');
  expect((await lower.boundingBox())?.height ?? 0).toBeCloseTo(before + 48, 0);

  await reload(page);
  await expect(lowerTitle(page)).toHaveText('Desk');

  // Esc in the lower tab closes it, the focus back on Open below.
  await page.getByRole('button', { name: 'Close Desk' }).focus();
  await page.keyboard.press('Escape');
  await expect(lowerTitle(page)).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Open below' })).toBeFocused();

  // Shift+click on a rail button: below; a plain click on it again: gone.
  await rail(page)
    .getByRole('button', { name: 'Show alerts' })
    .click({ modifiers: ['Shift'] });
  await expect(lowerTitle(page)).toHaveText('Alerts');
  await rail(page).getByRole('button', { name: 'Hide alerts' }).click();
  await expect(lowerTitle(page)).toHaveCount(0);
  await expect(page.locator('#sidebar-title')).toHaveText('Watchlist');
});

test('four charts beside a wide panel: every chart keeps its room, nothing overflows', async ({
  page,
}) => {
  await freshStart(page);
  await page.getByRole('button', { name: /^Chart grid: / }).click();
  await page.getByRole('menuitemradio', { name: 'Four charts' }).click();
  await openTab(page, 'Strategy');
  await page.getByRole('button', { name: 'Open below' }).click();
  await page.getByRole('menuitemcheckbox', { name: 'Watchlist' }).click();
  const charts = page.getByRole('group', { name: /^Chart \d: / });
  await expect(charts).toHaveCount(4);
  for (const chart of await charts.all()) {
    const box = await chart.boundingBox();
    expect(box?.width ?? 0).toBeGreaterThan(120);
  }
  expect(await overflow(page)).toBe(0);
});

test('at 1920 px wide is half the window; under 1100 px no Widen, no split', async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await freshStart(page);
  await openTab(page, 'Strategy');
  expect(await width(page)).toBeCloseTo(960, -1);
  await page.getByRole('button', { name: 'Open below' }).click();
  await page.getByRole('menuitemcheckbox', { name: 'News' }).click();
  await expect(lowerTitle(page)).toHaveText('News');

  await page.setViewportSize({ width: 1050, height: 800 });
  await expect(page.getByRole('button', { name: 'Open below' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: /^(Widen|Narrow) the panel$/ })).toHaveCount(0);
  await expect(lowerTitle(page)).toHaveCount(0);
  expect(await width(page)).toBeLessThanOrEqual(281);
  expect(await overflow(page)).toBe(0);
});
