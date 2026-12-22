import { expect, type Locator, type Page, test } from '@playwright/test';

import { expectAccessible, freshStart, openTab } from './fixtures.ts';
import { LANES } from './guideWalk.ts';

// LK12 (ADR 0233): a rule as gates and wires, each with its value on a bar.

const panel = (page: Page) => page.locator('#side-panel');

const RULE =
  'at_least(2, rsi(14) < 60, close > sma(20), adx(14) > 15) and not cross_below(close, sma(20)) and latch(volume > 1.2 * mean(volume, 20), close < sma(20))';

/** An Expression indicator with `text`, and its schematic. */
async function draw(page: Page, text: string) {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  await page.keyboard.type('expression');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await expect(dialog.getByRole('option').first()).toContainText('Expression');
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
  const pane = page.getByRole('list', { name: /^Expr/ });
  await pane.getByRole('button', { name: /^Edit settings: Expr/ }).click();
  const input = page.getByRole('textbox', { name: 'Expression', exact: true });
  await input.fill(text);
  await input.press('Tab');
  await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
  await page.mouse.move(0, 0);
  await pane.getByRole('button', { name: /^Schematic: Expr/ }).click();
  return panel(page);
}

const blocks = (drawing: Locator) => drawing.locator('[data-block]');
/** A block's button, named by its text and its value. */
const block = (drawing: Locator, text: string) =>
  drawing
    .locator('[data-block]')
    .filter({ has: drawing.page().locator(`title:text-is("${text}")`) });

test('LK12: an expression as gates: their values under the crosshair, its text, zoom', async ({
  page,
}) => {
  await freshStart(page);
  const side = await draw(page, RULE);
  const drawing = side.getByRole('group', { name: 'Schematic on AAPL' });
  await expect(blocks(drawing)).toHaveCount(17);
  await page.screenshot({ path: 'test-results/schematic.png' });

  // The scoreboard: the whole rule's value and the close are the legends', wherever the crosshair is.
  const pane = page.getByRole('list', { name: /^Expr/ });
  const whole = block(drawing, RULE);
  const close = block(drawing, 'close');
  const agree = async () => {
    await expect
      .poll(async () => {
        const legend = await pane.textContent();
        const own = /: (.+)$/.exec((await whole.getAttribute('aria-label')) ?? '')?.[1];
        return /([01])\.00/.exec(legend ?? '')?.[1] === (own === 'true' ? '1' : '0');
      })
      .toBe(true);
    const price = /: ([\d.]+)$/.exec((await close.getAttribute('aria-label')) ?? '')?.[1];
    await expect(page.getByLabel('Price legend', { exact: true })).toContainText(
      `C${price ?? '?'}`,
    );
  };
  await agree();
  const canvas = await page.getByTestId('chart-canvas').boundingBox();
  if (canvas === null) throw new Error('no chart');
  const seen = new Set<string | null>();
  for (const at of [0.1, 0.25, 0.4, 0.55, 0.7]) {
    await page.mouse.move(canvas.x + at * canvas.width * 0.85, canvas.y + 200);
    await agree();
    seen.add(await whole.getAttribute('aria-label'));
  }
  expect(seen.size).toBe(2); // true on some of them, not on others

  // A block marks its text, a part of the text its block.
  await page.mouse.move(0, 0);
  const text = side.getByRole('list', { name: 'The rule’s text' });
  await block(drawing, 'not cross_below(close, sma(20))').click();
  await expect(text.locator('mark')).toHaveText([
    'not ',
    'cross_below(',
    'close',
    ', ',
    'sma(20)',
    ')',
  ]);
  await text.getByText('rsi(14)').click();
  await expect(block(drawing, 'rsi(14)')).toHaveAttribute('aria-pressed', 'true');
  await expect(side).toContainText(/rsi\(14\) \d+\.\d\d/);
  // One block for a part read twice: a click on it marks all its places.
  await close.click();
  await expect(text.locator('mark')).toHaveText(['close', 'close', 'close']);

  const width = async () => (await drawing.boundingBox())?.width ?? 0;
  const fit = await width();
  await side.getByRole('button', { name: 'Zoom the schematic in' }).click();
  expect(await width()).toBeCloseTo(fit * 1.25, 0);
  // Dragged, it moves and marks nothing.
  const box = await drawing.locator('..').boundingBox();
  if (box === null) throw new Error('no drawing');
  const left = async () => (await drawing.boundingBox())?.x ?? 0;
  const before = await left();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 40, box.y + box.height / 2, { steps: 4 });
  await page.mouse.up();
  expect(await left()).toBeCloseTo(before + 40, 0);
  await expect(close).toHaveAttribute('aria-pressed', 'true');
  await side.getByRole('button', { name: 'Fit the schematic' }).click();
  await expect.poll(width).toBeCloseTo(fit, 0);
  await expectAccessible(page, 'Schematic');
});

test('LK12: a watcher’s form from the Watch board, on another interval and in a replay', async ({
  page,
}) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  try {
    await page.keyboard.press('Alt+Shift+8');
    await page.getByRole('button', { name: `Schematic: ${LANES.title} on AAPL` }).click();
    const side = panel(page);
    await expect(side.getByRole('combobox', { name: 'Rule' })).toHaveValue(`watcher:${made.id}`);
    await expect(side).toContainText('AAPL, 1D bars, adjusted');
    await expect(side).toContainText('20/11/2026');
    await page.screenshot({ path: 'test-results/schematic-watcher.png' });
    await page.getByRole('button', { name: '1 week' }).click();
    await expect(side).toContainText('This chart shows 1W bars');
    await side.getByRole('button', { name: 'Show 1D bars' }).click();
    await expect(side).not.toContainText('This chart shows');

    await openTab(page, 'Alerts');
    await page.getByRole('tab', { name: 'Watchers' }).click();
    await page.getByRole('button', { name: `Schematic: ${LANES.title}` }).click();
    await page.getByRole('button', { name: 'Replay', exact: true }).click();
    const bar = page.getByRole('toolbar', { name: 'Bar replay' });
    await bar.getByRole('button', { name: /^Start date/ }).click();
    const calendar = page.getByRole('dialog', { name: 'Start date' });
    await calendar.getByRole('combobox', { name: 'Year' }).selectOption('2024');
    await calendar.getByRole('combobox', { name: 'Month' }).selectOption('Jan');
    await calendar.getByRole('button', { name: '02/01/2024' }).click();
    await page.mouse.move(0, 0); // off the bars: the last one
    await expect(side).toContainText('02/01/2024 ·');
    for (let i = 0; i < 5; i += 1) await bar.getByRole('button', { name: 'Next bar' }).click();
    await page.mouse.move(0, 0);
    await expect(side).toContainText('09/01/2024 ·');
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('LK12: the editor draws the text as it is typed, and a large rule starts folded', async ({
  page,
}) => {
  await freshStart(page);
  const many = Array.from(
    { length: 12 },
    (_, i) => `(close > sma(${String(10 + i)}) and rsi(${String(5 + i)}) < 70)`,
  ).join(' or ');
  const side = await draw(page, many);
  const drawing = side.getByRole('group', { name: 'Schematic on AAPL' });
  await expect(drawing.getByRole('button', { name: /^Open the \d parts of/ })).toHaveCount(12);
  await page.screenshot({ path: 'test-results/schematic-folded.png' });
  await drawing
    .getByRole('button', { name: /^Open the \d parts of/ })
    .first()
    .click();
  await expect(block(drawing, 'rsi(5)')).toBeVisible();

  const pane = page.getByRole('list', { name: /^Expr/ });
  await pane.getByRole('button', { name: /^Edit settings: Expr/ }).click();
  await page.getByRole('button', { name: 'Edit Expression' }).click();
  const dialog = page.getByRole('dialog', { name: 'Expression', exact: true });
  const area = dialog.getByRole('textbox', { name: 'Expression text' });
  await area.fill('latch(rsi(14) < 30, rsi(14) > 60) and close > sma(20)');
  const inEditor = dialog.getByRole('group', { name: 'Schematic of the expression' });
  // the Result with them (LK13)
  await expect(blocks(inEditor)).toHaveCount(9);
  await expect(dialog).toContainText('AAPL’s last 1D bar');
  await block(inEditor, 'rsi(14) > 60').click();
  expect(
    await area.evaluate((el: HTMLTextAreaElement) =>
      el.value.slice(el.selectionStart, el.selectionEnd),
    ),
  ).toBe('rsi(14) > 60');
  await page.screenshot({ path: 'test-results/schematic-editor.png' });
  await expectAccessible(page, 'Expression editor');
});
