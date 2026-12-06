/**
 * Settings › Market data, Storage and the currency's new fields (DEF5, ADR 0129): a change applies
 * at once and `app.db` keeps it for a browser with nothing stored; a provider's key shows as set or
 * not (never the key); Clear the bars cache asks first and its Undo puts the bars back; the
 * sections fit a phone at Comfortable and 140% text.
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
  settings: {
    market_data: { quotes_s: number; news_min: number; fx_source: string };
    storage: { keep_daily: number; history_bars: number };
    currency: { home: string; brackets: boolean };
  };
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

test('Market data, Storage and Currency apply at once, and app.db keeps them', async ({ page }) => {
  const market = await section(page, 'Market data');
  await market.getByRole('combobox', { name: 'Watchlist prices every' }).selectOption('5');
  const news = market.getByLabel('Headlines every (minutes)');
  await news.fill('15');
  await news.press('Enter');
  await market.getByRole('combobox', { name: 'Dollar rate source' }).selectOption('yahoo');
  await market.getByRole('tab', { name: 'Storage' }).click();
  const daily = market.getByLabel('Keep daily');
  await daily.fill('14');
  await daily.press('Enter');
  await market.getByRole('tab', { name: 'Currency' }).click();
  await market.getByRole('combobox', { name: 'Home currency' }).selectOption('USD');
  await market.getByRole('checkbox', { name: /Totals in both currencies/ }).check();
  // The card's total in the preview: dollars first, the shekels in brackets.
  await expect(market.getByRole('row', { name: /A card’s total/ })).toContainText('(₪12,345.00)');
  await page.keyboard.press('Escape');
  await expect
    .poll(async () => {
      const s = (await saved(page)).settings;
      return [
        s.market_data.quotes_s,
        s.market_data.news_min,
        s.market_data.fx_source,
        s.storage.keep_daily,
        s.currency.home,
        s.currency.brackets,
      ];
    })
    .toEqual([5, 15, 'yahoo', 14, 'USD', true]);
  // A browser with nothing stored opens on the saved settings.
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  const again = await section(page, 'Market data');
  await expect(again.getByRole('combobox', { name: 'Watchlist prices every' })).toHaveValue('5');
  await expect(again.getByRole('combobox', { name: 'Dollar rate source' })).toHaveValue('yahoo');
});

test('the providers show their keys as set or not, never the key; the order waits for a restart', async ({
  page,
}) => {
  const market = await section(page, 'Market data');
  const providers = market.getByRole('list', { name: 'Providers' });
  await expect(providers.getByRole('listitem')).toHaveCount(3);
  await expect(providers).toContainText('No key needed');
  await expect(providers).toContainText(/No key: .*alpaca-keys\.ps1/);
  // The end-to-end backend runs on fixtures: Offline on whatever Settings says.
  await expect(market.getByRole('checkbox', { name: /Offline/ })).toBeChecked();
  await expect(market.getByRole('checkbox', { name: /Offline/ })).toBeDisabled();
  // A provider without a key stays off.
  await expect(market.getByRole('checkbox', { name: 'Alpaca' })).toBeDisabled();
  const status = (await (await page.request.get('/api/settings/status')).json()) as {
    providers: Record<string, unknown>[];
  };
  for (const p of status.providers) {
    expect(Object.keys(p).sort()).toEqual(['active', 'command', 'id', 'key']);
  }
});

test('Clear the bars cache asks first; Undo puts the bars back and the chart still draws', async ({
  page,
}) => {
  const storage = await section(page, 'Storage');
  await expect(storage.getByText('bars.db', { exact: true }).first()).toBeVisible();
  await storage.getByRole('button', { name: 'Clear the bars cache' }).click();
  const ask = page.getByRole('alertdialog');
  await expect(ask).toContainText('strategies, accounts and settings stay');
  await ask.getByRole('button', { name: 'Cancel' }).click();
  await expect(ask).toBeHidden();
  await storage.getByRole('button', { name: 'Clear the bars cache' }).click();
  await page.getByRole('alertdialog').getByRole('button', { name: 'Clear the bars cache' }).click();
  const cleared = page.getByRole('status').filter({ hasText: /Cleared [\d,]+ bars\./ });
  await expect(cleared).toBeVisible();
  await cleared.getByRole('button', { name: 'Undo' }).click();
  await expect(
    page.getByRole('status').filter({ hasText: /Put [\d,]+ bars back\./ }),
  ).toBeVisible();
  await page.keyboard.press('Escape');
  await reload(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test('at 375 px, Comfortable and 140% text, Market data and Storage fit: nothing sticks out', async ({
  page,
}) => {
  const look = await section(page, 'Appearance');
  await look.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await look.getByLabel('Text size').selectOption('1.4');
  await page.setViewportSize({ width: 375, height: 740 });
  const outside = () =>
    look.evaluate((dialog) =>
      [...dialog.querySelectorAll('select, input, button, label, p, dd')]
        .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1)
        .map((el) => `${el.tagName} ${el.textContent}`),
    );
  for (const name of ['Market data', 'Storage', 'Currency']) {
    await look.getByRole('tab', { name }).click();
    await expect(look.getByRole('tab', { name })).toHaveAttribute('aria-selected', 'true');
    await expect.poll(outside, { message: name }).toEqual([]);
  }
});
