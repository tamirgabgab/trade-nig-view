/**
 * The 2-digit rule (UX4, ADR 0105, the user's standing rule of 2026-12-05): no number on the main
 * screens shows more than 2 decimals. The exceptions the user decided carry `data-digits` (a
 * statistic, the ₪/$ rate, a price by a symbol's finer tick, a crypto quantity); input fields show
 * what was typed and are not read.
 */
import { expect, test, type Page } from '@playwright/test';

import { drawnDesk, eachStep } from './deskScan.ts';
import { clearDrawings, freshStart, openDetails, reload } from './fixtures.ts';

test.use({ viewport: { width: 1440, height: 900 } });

/** Every visible text with a number of 3 or more decimals, outside `[data-digits]`. */
async function overlong(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const found: string[] = [];
    const pattern = /(?<![\d.])\d[\d,]*\.\d{3,}(?![\d.])/;
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
      const text = node.textContent ?? '';
      const parent = node.parentElement;
      if (parent === null || !pattern.test(text)) continue;
      if (parent.closest('[data-digits], script, style, svg title') !== null) continue;
      if (!parent.checkVisibility()) continue;
      found.push(text.trim().slice(0, 120));
    }
    return found;
  });
}

async function view(page: Page, name: RegExp) {
  await page.getByRole('navigation', { name: 'Views' }).getByRole('button', { name }).click();
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test('the chart, its legends and its side panels show at most 2 decimals', async ({ page }) => {
  test.setTimeout(120_000);
  await expect.poll(() => overlong(page)).toEqual([]);
  await page.getByRole('button', { name: 'Show statistics' }).click();
  await expect.poll(() => overlong(page), { message: 'Statistics' }).toEqual([]);
  // The verdict cards and their Details (UX13): a statistic's 3 decimals are marked, the rest not.
  for (const name of ['Show regime', 'Show forecast', 'Show risk', 'Show volatility']) {
    await page.getByRole('button', { name }).click();
    await expect(page.getByRole('region', { name: 'Headline' })).toBeVisible({ timeout: 30_000 });
    await expect.poll(() => overlong(page), { message: name }).toEqual([]);
    await openDetails(page);
    await expect.poll(() => overlong(page), { message: `${name}: Details` }).toEqual([]);
  }
});

test('the Desk with a drawn plan shows at most 2 decimals in every step (DT14)', async ({
  page,
}) => {
  test.setTimeout(180_000);
  const steps = await drawnDesk(page);
  await eachStep(steps, async (title) => {
    await page.waitForTimeout(500);
    await expect.poll(() => overlong(page), { message: `Desk: ${title}` }).toEqual([]);
  });
  await clearDrawings(page);
});

test('Markets and Sectors show at most 2 decimals', async ({ page }) => {
  await view(page, /^Markets$/);
  await expect(page.getByRole('region', { name: 'Markets' })).toBeVisible();
  await expect.poll(() => overlong(page)).toEqual([]);
  await view(page, /^Sectors$/);
  const sectors = page.getByRole('region', { name: 'Sectors', exact: true });
  await expect(sectors).toBeVisible();
  await expect.poll(() => overlong(page)).toEqual([]);
  // The ETF lab (QB2b): its tables of weights, returns and costs; R² is a statistic (3).
  await sectors.getByRole('tab', { name: 'ETF lab' }).click();
  await expect(sectors.getByRole('table', { name: /against the portfolios/ })).toBeVisible({
    timeout: 30_000,
  });
  await expect.poll(() => overlong(page)).toEqual([]);
  // The other QB tabs (QB9's review): p, q and R² are statistics (3), the rest at most 2.
  for (const tab of ['Residuals', 'Portfolio', 'Relations', 'Universe']) {
    const button = sectors.getByRole('tab', { name: tab });
    await button.click();
    await expect(button).toHaveAttribute('aria-selected', 'true');
    await page.waitForTimeout(1_000);
    await expect.poll(() => overlong(page), { message: tab, timeout: 30_000 }).toEqual([]);
  }
});

test('the Planner and the Agents show at most 2 decimals', async ({ page }) => {
  await view(page, /^Planner$/);
  await expect(page.getByRole('region', { name: 'Planner' })).toBeVisible();
  await expect.poll(() => overlong(page)).toEqual([]);
  await view(page, /^Agents$/);
  const agents = page.getByRole('region', { name: 'Agents' });
  await expect(agents).toBeVisible();
  for (const tab of ['Recommendations', 'Ranking', 'Accounts', 'Paper agents', 'Reviews']) {
    await agents.getByRole('tab', { name: tab }).click();
    await expect.poll(() => overlong(page), { message: tab }).toEqual([]);
  }
});

/** Settings › Numbers (DEF1): open it on the gear. */
async function numbers(page: Page) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Numbers' }).click();
  return dialog;
}

test('Settings › Numbers: the preview and the app change at once, and app.db keeps it', async ({
  page,
}) => {
  const dialog = await numbers(page);
  const row = dialog.getByRole('row', { name: /^Number / });
  await expect(row).toContainText('−2.35');
  await dialog.getByRole('combobox', { name: 'Negative numbers' }).selectOption('parens');
  await expect(row).toContainText('(2.35)');
  await dialog.getByRole('combobox', { name: 'Prices' }).selectOption('fixed');
  await dialog.getByRole('combobox', { name: 'Price digits' }).selectOption('4');
  await page.keyboard.press('Escape');
  // The chart's legend writes its prices with 4 digits now, without a reload.
  await expect(page.getByLabel('Price legend')).toContainText(/\d\.\d{4}(?!\d)/);
  await expect
    .poll(async () => {
      const doc = (await (await page.request.get('/api/settings')).json()) as {
        settings: { numbers: { negative: string; price_digits: number } };
      };
      return [doc.settings.numbers.negative, doc.settings.numbers.price_digits];
    })
    .toEqual(['parens', 4]);
  // A browser with nothing stored opens on the saved settings.
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  await expect(page.getByLabel('Price legend')).toContainText(/\d\.\d{4}(?!\d)/);
  await expect((await numbers(page)).getByRole('row', { name: /^Number / })).toContainText(
    '(2.35)',
  );
});

test('the 2-digit rule holds whatever the number settings', async ({ page }) => {
  const dialog = await numbers(page);
  await dialog.getByRole('combobox', { name: 'Rounding' }).selectOption('trunc');
  await dialog.getByRole('combobox', { name: 'Thousands separator' }).selectOption('space');
  await dialog.getByRole('combobox', { name: 'Large numbers' }).selectOption('10K');
  await dialog.getByRole('combobox', { name: 'Zero' }).selectOption('bare');
  await dialog.getByRole('combobox', { name: 'Negative numbers' }).selectOption('red');
  await page.keyboard.press('Escape');
  await expect.poll(() => overlong(page)).toEqual([]);
  await page.getByRole('button', { name: 'Show statistics' }).click();
  await expect.poll(() => overlong(page), { message: 'Statistics' }).toEqual([]);
});
