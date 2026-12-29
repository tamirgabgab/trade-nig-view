/**
 * Settings › Keys & privacy and About (DEF11, ADR 0141): each key shows as set or not with its
 * command (never a key), the destinations come from the backend, the log level saves to `app.db`
 * and Reset section puts `.env`'s back; Copy diagnostics copies the versions, the data folder,
 * the keys as yes or no and the changed settings; both sections fit a phone.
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
  settings: { privacy: { log_level: string | null } };
}

const saved = async (page: Page) => (await (await page.request.get('/api/settings')).json()) as Doc;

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

test('Keys & privacy shows the keys and where what goes; the log level saves and resets', async ({
  page,
}) => {
  const dialog = await section(page, 'Keys & privacy');
  const keys = dialog.getByRole('list', { name: 'Keys' }).getByRole('listitem');
  // The end-to-end backend has no key, only a password for the second folder's backups (DH1).
  await expect(keys).toHaveCount(5);
  await expect(keys.nth(0)).toContainText(/Alpaca market data.*Not set.*alpaca-keys\.ps1/);
  await expect(keys.nth(1)).toContainText('Add ANTHROPIC_API_KEY to .env');
  await expect(keys.nth(3)).toContainText(/Telegram bot.*Not set.*telegram-setup\.ps1/); // NT1
  await expect(keys.nth(4)).toContainText(/Backup passwordSet.*In \.env as BACKUP_PASSWORD/);
  const out = dialog.getByRole('list', { name: 'What leaves the machine' });
  for (const host of [
    'data.alpaca.markets',
    'edge.boi.gov.il',
    'api.anthropic.com',
    'api.telegram.org',
  ]) {
    await expect(out).toContainText(host);
  }
  const level = dialog.getByRole('combobox', { name: 'Log level' });
  await expect(level).toHaveValue('env');
  await level.selectOption('DEBUG');
  await expect.poll(async () => (await saved(page)).settings.privacy.log_level).toBe('DEBUG');

  await page.keyboard.press('Escape');
  await reload(page);
  const again = await section(page, 'Keys & privacy');
  await expect(again.getByRole('combobox', { name: 'Log level' })).toHaveValue('DEBUG');
  await again.getByRole('button', { name: 'Reset section' }).click();
  await expect(again.getByRole('combobox', { name: 'Log level' })).toHaveValue('env');
  await expect.poll(async () => (await saved(page)).settings.privacy.log_level).toBeNull();
});

test('About copies the diagnostics: versions, data folder, keys as yes or no, changes', async ({
  page,
  context,
}) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  const dialog = await section(page, 'Keys & privacy');
  await dialog.getByRole('combobox', { name: 'Log level' }).selectOption('ERROR');
  await expect.poll(async () => (await saved(page)).settings.privacy.log_level).toBe('ERROR');
  await dialog.getByRole('tab', { name: 'About' }).click();
  await expect(dialog.getByText(/^3\.\d+\.\d+$/)).toBeVisible(); // Python
  await expect(dialog.getByText('Lightweight Charts', { exact: true })).toBeVisible();
  await dialog.getByRole('button', { name: 'Copy diagnostics' }).click();
  await expect(page.getByText('Copied the diagnostics (no key is in them)')).toBeVisible();
  const copied = JSON.parse(await page.evaluate(() => navigator.clipboard.readText())) as Record<
    string,
    unknown
  >;
  expect(copied).toMatchObject({
    app: '0.1.0',
    keys: { alpaca: false, anthropic: false, tiingo: false },
    log_level: 'ERROR',
    changed: { 'privacy.log_level': 'ERROR' },
    lightweight_charts: expect.stringMatching(/^5\./),
  });
  expect(String(copied['data_dir'])).not.toBe('');
});

test('at 375 px, Comfortable and 140% text, Keys & privacy and About fit', async ({ page }) => {
  const dialog = await section(page, 'Appearance');
  await dialog.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await dialog.getByLabel('Text size').selectOption('1.4');
  await page.setViewportSize({ width: 375, height: 740 });
  for (const tab of ['Keys & privacy', 'About']) {
    await dialog.getByRole('tab', { name: tab }).click();
    await expect(dialog.getByRole('tabpanel')).toContainText(
      tab === 'About' ? 'Copy diagnostics' : 'What leaves the machine',
    );
    await expect
      .poll(() =>
        dialog.evaluate((el) =>
          [...el.querySelectorAll('select, input, button, label, p, li, legend, code, dd')]
            .filter((e) => e.getBoundingClientRect().right > window.innerWidth + 1)
            .map((e) => `${e.tagName} ${e.textContent}`),
        ),
      )
      .toEqual([]);
  }
});
