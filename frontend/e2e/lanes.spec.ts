import { expect, test } from '@playwright/test';

import { crosshairTo, freshStart, openTab } from './fixtures.ts';
import { foldOf, GATE, LANES } from './guideWalk.ts';

// LK9 (ADR 0221): a watcher's rule and an Expression indicator's as 0/1 lanes under the chart.

test('LK9: a watcher’s rule in lanes, from the Watch board and the Alerts list', async ({
  page,
}) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  try {
    await page.keyboard.press('Alt+Shift+8');
    const row = page
      .getByRole('region', { name: 'Watch board rows' })
      .getByRole('row')
      .filter({ hasText: 'Dip or trend' });
    await row.getByRole('button', { name: 'Logic analyzer: Dip or trend on AAPL' }).click();

    const lanes = page.getByRole('region', { name: 'Logic analyzer' });
    const lane = lanes.locator('[data-lane]');
    await expect(lane).toHaveCount(6);
    await expect(lanes).toContainText('1D bars, adjusted');
    await expect(lane.nth(0)).toContainText('Rule');
    await expect(lane.nth(1)).toContainText('any of');
    await expect(lane.nth(2)).toContainText(/RSI 14 RSI < 45\.00\(\d+\.\d\d\)/); // its value on the bar
    // The rule on the bar is its groups' "and".
    const state = async (k: number) => lane.nth(k).locator('[data-state]').textContent();
    const groups = [await state(1), await state(4)];
    expect(await state(0)).toBe(groups.every((s) => s === '1') ? '1' : '0');
    await page.screenshot({ path: 'test-results/lanes.png' });

    // The expression opens into its parts, a group folds.
    await foldOf(lanes, GATE).click();
    await expect(lane).toHaveCount(9);
    await expect(lane.nth(6)).toContainText('close > sma(20)');
    await page.screenshot({ path: 'test-results/lanes-open.png' });
    await foldOf(lanes, 'any of').click();
    await expect(lane).toHaveCount(7);

    // The bar under the pointer, and a firing on one of them.
    const chart = page.getByTestId('chart-canvas');
    const box = await chart.boundingBox();
    if (box === null) throw new Error('no chart');
    const marks = lanes.locator('[data-mark]');
    let seen = '';
    for (let x = box.width - 90; x > box.width / 2 && seen === ''; x -= 6) {
      await crosshairTo(page, box.x + x, box.y + 100);
      if ((await marks.count()) > 0) seen = (await marks.textContent()) ?? '';
    }
    expect(seen).toMatch(/△ Would have fired: not in the log|× Not fired: re-arm/);
    await page.screenshot({ path: 'test-results/lanes-hover.png' });

    // The symbol follows the chart; another interval asks to go back.
    await page.locator('tr[data-symbol="MSFT"]').click();
    await expect(page.getByLabel('Price legend')).toContainText('Microsoft');
    await expect(lane).toHaveCount(7);
    await page.getByRole('button', { name: '1 week' }).click();
    await expect(lanes).toContainText('It reads 1D bars; this chart shows 1W.');
    await page.screenshot({ path: 'test-results/lanes-interval.png' });
    await lanes.getByRole('button', { name: 'Show 1D bars' }).click();
    await expect(lane).toHaveCount(7);
    await lanes.getByRole('button', { name: 'Close the Logic analyzer' }).click();
    await expect(lanes).toBeHidden();

    await openTab(page, 'Alerts');
    await page.getByRole('tab', { name: 'Watchers' }).click();
    await page.getByRole('button', { name: 'Logic analyzer: Dip or trend' }).click();
    await expect(page.getByLabel('Price legend')).toContainText('Apple');
    await expect(lane).toHaveCount(6);
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('LK9b: a lane is named and coloured, two are read as one bus, and it is there after a reload', async ({
  page,
}) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  const show = async () => {
    await page.getByRole('tab', { name: 'Watchers' }).click();
    await page.getByRole('button', { name: 'Logic analyzer: Dip or trend' }).click();
  };
  try {
    await openTab(page, 'Alerts');
    await show();
    const lanes = page.getByRole('region', { name: 'Logic analyzer' });
    const lane = lanes.locator('[data-lane]');
    await expect(lane).toHaveCount(6);
    const editor = page.getByRole('dialog', { name: /^Edit lane: / });
    const edit = (name: string) =>
      lanes.getByRole('button', { name: `Edit lane: ${name}` }).click();

    await edit('any of');
    await editor.getByLabel('Name').fill('Dip');
    await editor.getByLabel('Color').fill('#ff9800');
    await page.screenshot({ path: 'test-results/lanes-editor.png' });
    await page.keyboard.press('Escape');
    await expect(editor).toBeHidden();
    await expect(foldOf(lanes, 'Dip')).toBeVisible();

    // The two rows of the group as one value, their states side by side.
    const states = async () =>
      (await lane.locator('[data-state]').allTextContents()).map((s) => s.replace('–', 'x'));
    const [, , rsi, price] = await states();
    await lanes.getByRole('button', { name: /^Edit lane: RSI 14/ }).click();
    await editor.getByRole('checkbox', { name: /^Price > SMA 20/ }).check();
    await expect(editor).toHaveAccessibleName('Edit lane: Bus of 2 lanes');
    await expect(lane).toHaveCount(5);
    expect((await states())[1]).toBe(`${rsi ?? ''}${price ?? ''}`);
    await page.screenshot({ path: 'test-results/lanes-bus.png' });
    await editor.getByLabel('Value as').selectOption('Count (2/3)');
    await editor.getByLabel('Name').fill('Entry');
    const saved = page.waitForResponse(
      (r) => r.url().endsWith('/api/settings') && r.request().method() === 'PUT',
    );
    await page.keyboard.press('Escape');
    await saved;
    expect((await states())[1]).toMatch(/^[012]\/2$/);

    // Its look is kept with the settings; the watcher keeps its own words.
    await page.reload(); // with its Alerts tab
    await show();
    await expect(lane).toHaveCount(5);
    await expect(lane.nth(1)).toContainText('Entry');
    await expect(lane.nth(2)).toContainText('Dip');
    await foldOf(lanes, 'Entry').click();
    await expect(lane).toHaveCount(7);
    await expect(lane.nth(2)).toContainText('RSI 14 RSI < 45.00');

    await edit('Entry');
    await editor.getByRole('button', { name: 'Split the bus' }).click();
    await expect(lane).toHaveCount(6);
    await expect(editor).toBeHidden();
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('LK9: an expression on the chart in lanes; a number has none', async ({ page }) => {
  await freshStart(page);
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type('expression');
  await expect(dialog.getByRole('option').first()).toContainText('Expression');
  await page.keyboard.press('Enter');
  await page.mouse.move(0, 0);
  const pane = page.getByRole('list', { name: 'Expr pane' });
  await pane.getByRole('button', { name: /^Logic analyzer: Expr/ }).click();
  const lanes = page.getByRole('region', { name: 'Logic analyzer' });
  await expect(lanes).toContainText('This expression is a number: compare it');
  await page.screenshot({ path: 'test-results/lanes-number.png' });

  await pane.getByRole('button', { name: /^Edit settings: Expr/ }).click();
  const input = page.getByRole('textbox', { name: 'Expression', exact: true });
  await input.fill('close > sma(20) and rsi(14) < 60');
  await input.press('Tab');
  await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
  const lane = lanes.locator('[data-lane]');
  await expect(lane).toHaveCount(3); // the expression, then its two parts
  const states = await lane.locator('[data-state]').allTextContents();
  expect(states[0]).toBe(states[1] === '1' && states[2] === '1' ? '1' : '0');
  await page.screenshot({ path: 'test-results/lanes-expression.png' });

  // A name stays when a number of the expression changes (LK9b), and not in another expression.
  await lanes.getByRole('button', { name: /^Edit lane: rsi\(14\)/ }).click();
  await page.keyboard.type('Calm'); // the name's field has the focus: no symbol search
  await page.keyboard.press('Escape');
  await expect(lane.nth(2)).toContainText('Calm');
  const rewrite = async (text: string) => {
    await page.getByRole('button', { name: /^Edit settings: Expr/ }).click();
    await input.fill(text);
    await input.press('Tab');
    await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
  };
  await rewrite('close > sma(20) and rsi(14) < 55.5');
  await expect(lane.nth(2)).toHaveAttribute('data-lane', '2');
  await expect(lane.nth(2)).toContainText('Calm');
  await rewrite('rsi(14) < 55.5 and close > sma(20)');
  await expect(lane.nth(2)).toContainText('close > sma(20)');
});
