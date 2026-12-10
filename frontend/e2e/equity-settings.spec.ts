/**
 * Settings › Equity (DEF9, ADR 0137): a change is kept in `app.db` and a new Equity plan follows
 * it until a value is typed; Save as my default and Reset to app default write the section; the
 * year's tax names the assumed CPI it used; the section fits a phone at Comfortable and 140% text.
 */
import { expect, test, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

async function section(page: Page, name: string) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name }).click();
  return dialog;
}

interface Doc {
  revision: number;
  settings: { equity: { points: number; assumed_cpi_pct: number } };
}

const saved = async (page: Page) => (await (await page.request.get('/api/settings')).json()) as Doc;

async function equityTab(page: Page) {
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Planner' })
    .click();
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByRole('tab', { name: 'Equity' }).click();
  return planner.getByRole('tabpanel', { name: 'Equity' });
}

async function setNumber(page: Page, label: string, value: string) {
  const dialog = await section(page, 'Equity');
  const field = dialog.getByRole('spinbutton', { name: label });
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

test('the Equity tab follows Settings › Equity until a value is typed; the buttons write it', async ({
  page,
}) => {
  await setNumber(page, 'Credit points', '3');
  await expect.poll(async () => (await saved(page)).settings.equity.points).toBe(3);
  const equity = await equityTab(page);
  const points = equity.getByLabel('Credit points');
  await expect(points).toHaveValue('3');
  await points.fill('4');
  await points.press('Tab');
  // Typed: a later change in Settings leaves it.
  await setNumber(page, 'Credit points', '2.5');
  await expect(points).toHaveValue('4');
  // Save as my default writes Settings › Equity; Reset to app default goes back to the app's.
  await equity.getByRole('button', { name: 'Save as my default' }).click();
  await expect.poll(async () => (await saved(page)).settings.equity.points).toBe(4);
  await equity.getByRole('button', { name: 'Reset to app default' }).click();
  await expect(points).toHaveValue('2.25');
  await expect.poll(async () => (await saved(page)).settings.equity.points).toBe(2.25);

  // A browser with nothing stored opens on the saved settings.
  await setNumber(page, 'Credit points', '3');
  await expect.poll(async () => (await saved(page)).settings.equity.points).toBe(3);
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  await expect((await equityTab(page)).getByLabel('Credit points')).toHaveValue('3');
});

test('the year’s tax names the assumed CPI it used', async ({ page }) => {
  await setNumber(page, 'Assumed CPI % a year', '3');
  await expect.poll(async () => (await saved(page)).settings.equity.assumed_cpi_pct).toBe(3);
  const equity = await equityTab(page);
  const year = String(new Date().getFullYear() + 3);
  await equity.getByRole('combobox', { name: 'Tax year' }).selectOption(year);
  await equity.getByLabel('Gross salary ₪ a month').fill('25000');
  await expect(equity.getByText(/move by an assumed/)).toContainText('assumed 3.00% CPI a year');
});

test('at 375 px, Comfortable and 140% text, Equity fits: nothing sticks out', async ({ page }) => {
  const look = await section(page, 'Appearance');
  await look.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await look.getByLabel('Text size').selectOption('1.4');
  await page.setViewportSize({ width: 375, height: 740 });
  await look.getByRole('tab', { name: 'Equity' }).click();
  await expect(look.getByRole('tab', { name: 'Equity' })).toHaveAttribute('aria-selected', 'true');
  const outside = () =>
    look.evaluate((dialog) =>
      [...dialog.querySelectorAll('select, input, button, label, p, legend')]
        .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1)
        .map((el) => `${el.tagName} ${el.textContent}`),
    );
  await expect.poll(outside).toEqual([]);
  // The Equity tab and its new buttons too.
  await page.keyboard.press('Escape');
  const equity = await equityTab(page);
  await expect(equity.getByRole('button', { name: 'Reset to app default' })).toBeVisible();
  const tab = () =>
    equity.evaluate((panel) =>
      [...panel.querySelectorAll('select, input, button, label')]
        .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1)
        .map((el) => `${el.tagName} ${el.textContent}`),
    );
  await expect.poll(tab).toEqual([]);
});
