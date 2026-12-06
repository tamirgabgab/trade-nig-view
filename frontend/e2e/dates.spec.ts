/**
 * Settings › Dates & time and Currency (DEF2, ADR 0121): a change shows at once on the app's own
 * screens, and `app.db` keeps it for a browser with nothing stored.
 */
import { expect, test, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

async function section(page: Page, name: string) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name }).click();
  return dialog;
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test('Dates & time and Currency change the app at once, and app.db keeps them', async ({
  page,
}) => {
  const clock = page.getByTitle(/^Chart time zone: /);
  await expect(clock).toHaveText(/^\d{2}:\d{2}:\d{2} UTC/);
  const dates = await section(page, 'Dates & time');
  const preview = dates.getByRole('table', { name: 'Date preview' });
  await expect(preview).toContainText('20/11/2026');
  await dates.getByRole('combobox', { name: 'Date format' }).selectOption('iso');
  await dates.getByRole('combobox', { name: 'Clock' }).selectOption('12h');
  await expect(preview).toContainText('2026-11-20');
  await expect(clock).toHaveText(/^\d{1,2}:\d{2}:\d{2} [AP]M UTC/);
  await dates.getByRole('tab', { name: 'Currency' }).click();
  await dates.getByRole('combobox', { name: 'Shekel sign' }).selectOption('ILS');
  await expect(dates.getByRole('table', { name: 'Currency preview' })).toContainText(
    'ILS 1,234.00',
  );
  await page.keyboard.press('Escape');
  await expect
    .poll(async () => {
      const doc = (await (await page.request.get('/api/settings')).json()) as {
        settings: { dates: { format: string; clock: string }; currency: { shekel: string } };
      };
      const s = doc.settings;
      return [s.dates.format, s.dates.clock, s.currency.shekel];
    })
    .toEqual(['iso', '12h', 'ILS']);
  // A browser with nothing stored opens on the saved settings.
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  await expect(clock).toHaveText(/[AP]M UTC/);
  const again = await section(page, 'Dates & time');
  await expect(again.getByRole('table', { name: 'Date preview' })).toContainText('2026-11-20');
});
