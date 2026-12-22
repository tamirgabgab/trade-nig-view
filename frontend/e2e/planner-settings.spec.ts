/**
 * Settings › Planner (DEF8, ADR 0138): a change is kept in `app.db` and the Planner's forms follow
 * it until a value is typed; Save as my default and Reset to app default write the section; the
 * alert timings and the news marks are Day trading's; the section fits a phone at Comfortable and
 * 140% text.
 */
import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

async function section(page: Page, name: string) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name, exact: true }).click();
  return dialog;
}

interface Doc {
  revision: number;
  settings: {
    planner: { worlds: number; seed: number };
    day_trading: { alerts: { price_check_s: number }; news: { marks: boolean } };
  };
}

const saved = async (page: Page) => (await (await page.request.get('/api/settings')).json()) as Doc;

async function compareTab(page: Page) {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Compare' }).click();
  return planner.getByRole('tabpanel', { name: 'Compare' });
}

async function setNumber(page: Page, label: string, value: string) {
  const dialog = await section(page, 'Planner');
  const field = dialog.getByRole('spinbutton', { name: label, exact: true });
  await field.fill(value);
  await field.press('Enter');
  await page.keyboard.press('Escape');
}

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

test('Compare follows Settings › Planner until a value is typed; the buttons write it', async ({
  page,
}) => {
  await setNumber(page, 'Worlds', '800');
  await expect.poll(async () => (await saved(page)).settings.planner.worlds).toBe(800);
  const compare = await compareTab(page);
  const worlds = compare.getByLabel('Worlds', { exact: true });
  const seed = compare.getByLabel('Seed', { exact: true });
  await expect(worlds).toHaveValue('800');
  await expect(seed).toHaveValue('1');
  await seed.fill('7');
  await seed.press('Tab');
  // Typed: a later change in Settings leaves it, and the fields not typed go on following.
  await setNumber(page, 'Seed', '3');
  await setNumber(page, 'Worlds', '900');
  await expect(seed).toHaveValue('7');
  await expect(worlds).toHaveValue('900');
  // Save as my default writes the form's group; Reset to app default goes back to the app's.
  await compare.getByRole('button', { name: 'Save as my default' }).click();
  await expect.poll(async () => (await saved(page)).settings.planner.seed).toBe(7);
  await compare.getByRole('button', { name: 'Reset to app default' }).click();
  await expect(worlds).toHaveValue('1000');
  await expect(seed).toHaveValue('1');
  await expect.poll(async () => (await saved(page)).settings.planner.worlds).toBe(1000);
});

test('the alert timings and the news marks are kept in Settings › Day trading', async ({
  page,
}) => {
  const dialog = await section(page, 'Day trading');
  await dialog.getByRole('combobox', { name: 'Price check every' }).selectOption('30');
  await expect
    .poll(async () => (await saved(page)).settings.day_trading.alerts.price_check_s)
    .toBe(30);
  await dialog.getByRole('checkbox', { name: 'Show news marks on the chart' }).check();
  await expect.poll(async () => (await saved(page)).settings.day_trading.news.marks).toBe(true);
});

test('at 375 px, Comfortable and 140% text, Planner and Tax fit: nothing sticks out', async ({
  page,
}) => {
  const look = await section(page, 'Appearance');
  await look.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await look.getByLabel('Text size').selectOption('1.4');
  await page.setViewportSize({ width: 375, height: 740 });
  const outside = () =>
    look.evaluate((dialog) =>
      [...dialog.querySelectorAll('select, input, button, label, p, legend')]
        .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1)
        .map((el) => `${el.tagName} ${el.textContent}`),
    );
  for (const name of ['Planner', 'Tax']) {
    const tab = look.getByRole('tab', { name, exact: true });
    await tab.click();
    await expect(tab).toHaveAttribute('aria-selected', 'true');
    await expect.poll(outside).toEqual([]);
  }
});
