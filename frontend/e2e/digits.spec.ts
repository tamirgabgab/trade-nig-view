/**
 * The 2-digit rule (UX4, ADR 0104, the user's standing rule of 2026-12-05): no number on the main
 * screens shows more than 2 decimals. The exceptions the user decided carry `data-digits` (a
 * statistic, the ₪/$ rate, a price by a symbol's finer tick, a crypto quantity); input fields show
 * what was typed and are not read.
 */
import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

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
  await expect.poll(() => overlong(page)).toEqual([]);
  for (const tab of ['Risk', 'Statistics', 'Volatility']) {
    const button = page.getByRole('tab', { name: tab });
    if ((await button.count()) === 0) continue;
    await button.first().click();
    await expect.poll(() => overlong(page), { message: tab }).toEqual([]);
  }
});

test('Markets and Sectors show at most 2 decimals', async ({ page }) => {
  await view(page, /^Markets$/);
  await expect(page.getByRole('region', { name: 'Markets' })).toBeVisible();
  await expect.poll(() => overlong(page)).toEqual([]);
  await view(page, /^(Sectors|Research)$/);
  await expect(page.getByRole('region', { name: /Sectors|Research/ })).toBeVisible();
  await expect.poll(() => overlong(page)).toEqual([]);
});

test('the Planner and the Agents show at most 2 decimals', async ({ page }) => {
  await view(page, /^Planner$/);
  await expect(page.getByRole('region', { name: 'Planner' })).toBeVisible();
  await expect.poll(() => overlong(page)).toEqual([]);
  await view(page, /^Agents$/);
  const agents = page.getByRole('region', { name: 'Agents' });
  await expect(agents).toBeVisible();
  for (const tab of ['Recommendations', 'Accounts', 'Paper agents', 'Reviews']) {
    await agents.getByRole('tab', { name: tab }).click();
    await expect.poll(() => overlong(page), { message: tab }).toEqual([]);
  }
});
