import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';
import { LANES } from './guideWalk.ts';

// WV1 (ADR 0258): Find on the chart. What it finds and the replay that runs until it are in
// demo-wv.spec.ts; here are the ways in and out, and what it says when it cannot look.

const bar = (page: Page) => page.getByRole('search', { name: 'Find on the chart' });
const field = (page: Page) => bar(page).getByRole('textbox', { name: 'Condition to find' });
const status = (page: Page) => bar(page).getByRole('status');

test('opens from the keys, Ctrl+K and the chart’s menu, with the field ready to type in', async ({
  page,
}) => {
  await freshStart(page);
  const canvas = page.getByTestId('chart-canvas');
  await canvas.click({ position: { x: 300, y: 200 } });
  await page.keyboard.press('Control+f');
  await expect(field(page)).toBeFocused();
  await page.keyboard.type('close >');
  await expect(bar(page)).toContainText('Column 8: ');
  await expect(status(page)).toHaveText('');
  await page.keyboard.type(' 0');
  await expect(status(page)).toHaveText('1 found'); // true from the first bar on: one time
  await page.keyboard.press('Control+f'); // again: the text is selected, to type over
  await page.keyboard.type('rsi(14)');
  await expect(bar(page)).toContainText('A number is not true or false');
  await page.keyboard.press('Escape');
  await expect(bar(page)).toBeHidden();

  await page.keyboard.press('Control+k');
  await page.keyboard.type('find a condition');
  await page.keyboard.press('Enter');
  await expect(field(page)).toBeFocused();
  await bar(page).getByRole('button', { name: 'Close Find' }).click();

  await canvas.click({ button: 'right', position: { x: 300, y: 200 } });
  await page.getByRole('menuitem', { name: 'Find a condition' }).click();
  await expect(field(page)).toBeFocused();
  await page.keyboard.press('Escape');

  // Another page, and the guide over the chart, keep the browser's own Ctrl+F.
  await page.getByRole('button', { name: 'Markets', exact: true }).click();
  await page.keyboard.press('Control+f');
  await expect(bar(page)).toBeHidden();
  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await expect(canvas).toBeVisible();
  await expect(bar(page)).toBeHidden();
});

test('another symbol or interval asks again; a watcher of other bars says which', async ({
  page,
}) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  try {
    await page.keyboard.press('Control+f');
    await page.keyboard.type('close < sma(200)');
    await page.keyboard.press('Enter');
    await expect(status(page)).toHaveText(/^(\d+) of \1 · \d\d\/\d\d\/\d{4}$/);
    const first = await status(page).textContent();
    await page.locator('tr[data-symbol="MSFT"]').click();
    await expect(page.getByLabel('Price legend')).toContainText('Microsoft');
    await expect(status(page)).toHaveText(/^\d+ found$/);
    await field(page).press('Enter');
    await expect(status(page)).toHaveText(/^(\d+) of \1 · /);
    expect(await status(page).textContent()).not.toBe(first);

    await page.keyboard.press('Alt+Shift+8');
    const row = page
      .getByRole('region', { name: 'Watch board rows' })
      .getByRole('row')
      .filter({ hasText: 'Dip or trend' });
    await row.getByRole('button', { name: 'Logic analyzer: Dip or trend on AAPL' }).click();
    const lanes = page.getByRole('region', { name: 'Logic analyzer' });
    const own = lanes.getByRole('button', { name: 'Find its firings' });
    await own.hover();
    await expect(own.locator('[class*="tooltip"]')).toHaveCSS('opacity', '1');
    await own.click();
    await expect(status(page)).toHaveText(/^\d+ found$/);
    // Nothing of the lanes was pushed aside, and the keys work: Enter goes back from the newest.
    expect(await lanes.evaluate((e) => e.scrollLeft)).toBe(0);
    await page.keyboard.press('Enter');
    await expect(status(page)).toHaveText(/^(\d+) of \1 · /);
    await page.getByRole('button', { name: '1 week' }).click();
    await expect(status(page)).toHaveText('It reads 1D bars; this chart shows 1W');
    await lanes.getByRole('button', { name: 'Close the Logic analyzer' }).click();
    await expect(field(page)).toHaveValue('close < sma(200)');
    await expect(status(page)).toHaveText(/^\d+ found$/);
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});
