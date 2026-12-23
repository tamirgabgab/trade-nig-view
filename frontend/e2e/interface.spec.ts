/**
 * Settings › General and the interface of Appearance (DEF3, ADR 0123): a change shows at once on
 * the app's own screens, fits a phone, and `app.db` keeps it for a browser with nothing stored.
 */
import { expect, test, type Locator, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

async function section(page: Page, name: string) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name }).click();
  return dialog;
}

const colorOf = (where: Locator) => where.evaluate((el) => getComputedStyle(el).color);

// Dark theme: today's up text, and the reversed pair's (red up).
const GREEN_TEXT = 'rgb(97, 190, 174)';
const RED_TEXT = 'rgb(248, 146, 155)';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test('the gain/loss pair, the density and the fonts reach the app at once, and app.db keeps them', async ({
  page,
}) => {
  const html = page.locator('html');
  // SPX's day in the watchlist and on Markets' tiles: a gain.
  const gain = page.getByRole('gridcell', { name: '+0.38%' });
  await expect.poll(() => colorOf(gain)).toBe(GREEN_TEXT);
  const look = await section(page, 'Appearance');
  await look.getByRole('combobox', { name: 'Gain and loss colors' }).selectOption('reverse');
  await look.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await look.getByRole('combobox', { name: 'Numbers font' }).selectOption('mono');
  await look.getByRole('combobox', { name: 'Focus ring' }).selectOption('bold');
  await expect(html).toHaveAttribute('data-pnl', 'reverse');
  // Comfortable: controls 32 px tall.
  const control = look.getByRole('combobox', { name: 'Density' });
  expect((await control.boundingBox())?.height).toBeCloseTo(32, 0);
  await page.keyboard.press('Escape');
  await expect.poll(() => colorOf(gain)).toBe(RED_TEXT);
  // Markets writes its gains in the same colour.
  await page.getByRole('button', { name: 'Markets', exact: true }).click();
  const markets = page.getByRole('region', { name: 'Markets' });
  await expect.poll(() => colorOf(markets.getByText(/^\+[\d.,]+%$/).first())).toBe(RED_TEXT);
  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await expect
    .poll(async () => {
      const doc = (await (await page.request.get('/api/settings')).json()) as {
        settings: { appearance: { pnl: string; density: string; number_font: string } };
      };
      const a = doc.settings.appearance;
      return [a.pnl, a.density, a.number_font];
    })
    .toEqual(['reverse', 'comfortable', 'mono']);
  // A browser with nothing stored opens on the saved look.
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  await expect(html).toHaveAttribute('data-pnl', 'reverse');
  await expect(html).toHaveAttribute('data-density', 'comfortable');
  await expect(html).toHaveAttribute('data-number-font', 'mono');
  await expect(html).toHaveAttribute('data-focus', 'bold');
});

test('at 375 px, Comfortable and 140% text, Settings still fits: nothing sticks out sideways', async ({
  page,
}) => {
  const look = await section(page, 'Appearance');
  await look.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await look.getByLabel('Text size').selectOption('1.4');
  await page.setViewportSize({ width: 375, height: 740 });
  // Every control of the dialog inside the window, and its sections never scroll sideways.
  const outside = () =>
    look.evaluate((dialog) =>
      [...dialog.querySelectorAll('select, input, button, label, p')]
        .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1)
        .map((el) => `${el.tagName} ${el.textContent}`),
    );
  for (const name of ['Appearance', 'General']) {
    await look.getByRole('tab', { name }).click();
    await expect.poll(outside, { message: name }).toEqual([]);
  }
});

test('General: the start-up view and the start-up chart; an address still wins', async ({
  page,
}) => {
  const general = await section(page, 'General');
  await general.getByRole('combobox', { name: 'Start-up view' }).selectOption('markets');
  await general.getByRole('checkbox', { name: /Restore the last session/ }).uncheck();
  await general.getByRole('combobox', { name: 'Start-up interval' }).selectOption('1W');
  await page.keyboard.press('Escape');
  await expect
    .poll(async () => {
      const doc = (await (await page.request.get('/api/settings')).json()) as {
        settings: { general: { start_view: string; restore_session: boolean } };
      };
      return [doc.settings.general.start_view, doc.settings.general.restore_session];
    })
    .toEqual(['markets', false]);
  await page.goto('/');
  await expect(page.getByRole('region', { name: 'Markets' })).toBeVisible();
  await page.goto('/#/chart');
  await expect(page.getByRole('region', { name: 'Markets' })).toBeHidden();
  // Restore off: one chart on the start-up symbol (AAPL) and interval.
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1W');
});

test('Ask before: Always asks before a single removal; Undo stays', async ({ page }) => {
  const general = await section(page, 'General');
  await general.getByRole('combobox', { name: 'Ask before' }).selectOption('always');
  await page.keyboard.press('Escape');
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  await page.keyboard.type('ema');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog', { name: 'Indicators' })).toBeHidden();
  await page.getByRole('button', { name: 'Remove EMA 9' }).click();
  const ask = page.getByRole('alertdialog');
  await expect(ask).toContainText('Undo in the next message puts it back.');
  await ask.getByRole('button', { name: 'Cancel' }).click();
  await expect(page.getByRole('button', { name: 'Remove EMA 9' })).toBeVisible();
  await page.getByRole('button', { name: 'Remove EMA 9' }).click();
  await page.getByRole('alertdialog').getByRole('button', { name: 'Remove EMA 9' }).click();
  const toast = page.getByRole('status').filter({ hasText: 'Removed EMA 9' });
  await toast.getByRole('button', { name: 'Undo' }).click();
  await expect(page.getByRole('button', { name: 'Remove EMA 9' })).toBeVisible();
});
