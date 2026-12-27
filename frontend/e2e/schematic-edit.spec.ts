import { expect, type Page, test } from '@playwright/test';

import { block, expectAccessible, freshStart, openTab } from './fixtures.ts';
import { LANES } from './guideWalk.ts';

// LK13 (ADR 0237): an expression is changed as a drawing, and its text follows.

/** An Expression indicator on the chart, with its full editor open on `text`. */
async function openEditor(page: Page, text: string) {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  await page.keyboard.type('expression');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await expect(dialog.getByRole('option').first()).toContainText('Expression');
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
  const pane = page.getByRole('list', { name: /^Expr/ });
  await pane.getByRole('button', { name: /^Edit settings: Expr/ }).click();
  await page.getByRole('button', { name: 'Edit Expression', exact: true }).click();
  const parts = partsOf(page);
  await parts.text.fill(text);
  return parts;
}

const partsOf = (page: Page) => {
  const editor = page.getByRole('dialog', { name: 'Expression', exact: true });
  return {
    editor,
    text: editor.getByRole('textbox', { name: 'Expression text' }),
    drawing: editor.getByRole('group', { name: 'Schematic of the expression' }),
    search: page.getByRole('combobox', { name: 'Search blocks' }),
    use: editor.getByRole('button', { name: 'Use expression' }),
  };
};

/** Pick the first block found by `words` in the open list. */
async function pick(page: Page, words: string) {
  const { search } = partsOf(page);
  await expect(search).toBeFocused();
  await expect(
    page.getByRole('listbox', { name: 'Blocks that fit' }).getByRole('option').first(),
  ).toBeVisible();
  await search.fill(words);
  await page.keyboard.press('Enter');
  await expect(search).toBeHidden();
}

test('LK13: a rule drawn from nothing: the lists, a wire, the block’s line, undo', async ({
  page,
}) => {
  await freshStart(page);
  const { editor, text, drawing, use } = await openEditor(page, '');
  await expect(editor).toContainText('The drawing is not an expression yet');
  await drawing.getByRole('button', { name: 'Input 1 of Result: empty' }).click();
  await pick(page, 'both are');
  await drawing.getByRole('button', { name: 'Input 1 of _ and _: empty' }).click();
  await pick(page, 'below');
  await drawing.getByRole('button', { name: 'Input 1 of _ < _: empty' }).click();
  await pick(page, 'rsi');
  await drawing.getByRole('button', { name: 'Input 2 of rsi(14) < _: empty' }).click();
  await pick(page, '30');
  await expect(text).toHaveValue(''); // a half drawing is no expression
  await page.screenshot({ path: 'test-results/schematic-edit.png' });
  await expectAccessible(page, 'Expression editor');

  // The other input from the keyboard alone: the marked block's own line.
  await block(drawing, 'rsi(14) < 30 and _').focus();
  await page.keyboard.press('Enter');
  const line = editor.getByRole('group', { name: 'Block rsi(14) < 30 and _' });
  await line.getByRole('button', { name: 'Input 2: empty' }).press('Enter');
  await pick(page, 'close > sma(20)');
  await expect(text).toHaveValue('rsi(14) < 30 and close > sma(20)');
  await expect(editor).not.toContainText('empty input');

  // A block on a wire, an operator and a parameter.
  await drawing
    .getByRole('button', { name: 'Input 2 of rsi(14) < 30 and close > sma(20)' })
    .click();
  await pick(page, 'held');
  await expect(text).toHaveValue('rsi(14) < 30 and held(close > sma(20), 5)');
  const held = editor.getByRole('group', { name: 'Block held(close > sma(20), 5)' });
  await held.getByRole('textbox').fill('3');
  await held.getByRole('textbox').press('Enter');
  await expect(text).toHaveValue('rsi(14) < 30 and held(close > sma(20), 3)');
  // The text is ahead of the drawing, and a click on the drawing before it marks nothing.
  await expect(block(drawing, 'held(close > sma(20), 3)')).toBeVisible();
  await block(drawing, 'rsi(14) < 30').click();
  await expect(editor).toContainText('True or false, from');
  // The check of the text comes back late, and the drawing under it stays where it is.
  await page.route('**/api/expressions/check', async (route) => {
    await new Promise((done) => setTimeout(done, 1500));
    await route.continue();
  });
  const top = async () => (await drawing.boundingBox())?.y;
  const at = await top();
  await editor.getByRole('combobox', { name: 'Change to' }).selectOption('<=');
  await expect(text).toHaveValue('rsi(14) <= 30 and held(close > sma(20), 3)');
  await expect(editor).not.toContainText('True or false, from');
  expect(await top()).toBe(at);

  // Taken out, what fed it stays loose; its wire is dragged to the empty input.
  await block(drawing, 'held(close > sma(20), 3)').click();
  await page.keyboard.press('Delete');
  await expect(editor).toContainText('1 loose part, not in the expression');
  await expect(text).toHaveValue('rsi(14) <= 30 and held(close > sma(20), 3)');
  await page.screenshot({ path: 'test-results/schematic-edit-loose.png' });
  const from = await block(drawing, 'close > sma(20)').getAttribute('data-block');
  await drawing
    .locator(`[data-out="${from ?? ''}"]`)
    .dragTo(drawing.getByRole('button', { name: 'Input 2 of rsi(14) <= 30 and _: empty' }));
  await expect(text).toHaveValue('rsi(14) <= 30 and close > sma(20)');
  await expect(editor).not.toContainText('loose part');
  await page.unrouteAll({ behavior: 'wait' });

  // One history over the drawing and the text.
  await page.keyboard.press('Control+z');
  await expect(editor).toContainText('1 loose part');
  await page.keyboard.press('Control+z');
  await expect(block(drawing, 'held(close > sma(20), 3)')).toBeVisible();
  await page.keyboard.press('Control+y');
  await page.keyboard.press('Control+y');
  await expect(text).toHaveValue('rsi(14) <= 30 and close > sma(20)');
  await text.press('End');
  await page.keyboard.type(' or');
  await expect(editor).toContainText('Correct the text to change the drawing');
  await page.keyboard.press('Control+z');
  await expect(text).toHaveValue('rsi(14) <= 30 and close > sma(20)');

  // A letter on a block opens nothing, and a parameter left by the click on Use is in the text.
  await block(drawing, 'rsi(14)').click();
  await page.keyboard.press('r');
  await expect(page.getByRole('dialog')).toHaveCount(2); // the settings and the editor
  const line14 = editor.getByRole('group', { name: 'Block rsi(14)', exact: true });
  await line14.getByRole('textbox').first().fill('7');
  await use.click();
  await expect(page.getByRole('textbox', { name: 'Expression', exact: true })).toHaveValue(
    'rsi(7) <= 30 and close > sma(20)',
  );
});

test('LK16: a block’s fields stay under the keys and the mouse while the drawing follows', async ({
  page,
}) => {
  await freshStart(page);
  const { editor, text, drawing, use } = await openEditor(page, 'macd(12, 26, 9).macd > 0');
  // Each answer takes a moment, as a rule over a long history does.
  for (const path of ['**/api/schematic', '**/api/schematic/edit'])
    await page.route(path, async (route) => {
      await new Promise((done) => setTimeout(done, 150));
      await route.continue();
    });
  await block(drawing, 'macd(12, 26, 9).macd').click();
  await editor.getByRole('textbox', { name: 'Fast length' }).fill('10');
  await page.keyboard.press('Tab');
  await page.keyboard.type('30', { delay: 60 });
  await page.keyboard.press('Tab');
  await expect(text).toHaveValue('macd(10, 30, 9).macd > 0');
  await expect(page.getByRole('dialog')).toHaveCount(2); // the settings and the editor
  await expect(editor.getByRole('textbox', { name: 'Slow length' })).toHaveValue('30');

  // A button is under the pointer until it is let go, and takes the value that was left by it.
  const press = async (name: string) => {
    await editor.getByRole('button', { name }).hover();
    await page.mouse.down();
    await page.waitForTimeout(220);
    await page.mouse.up();
  };
  await editor.getByRole('textbox', { name: 'Expression name' }).fill('fast');
  await editor.getByRole('textbox', { name: 'Fast length' }).fill('8');
  await press('Save expression');
  await expect(editor.getByRole('listitem').filter({ hasText: '$fast' })).toContainText(
    'macd(8, 30, 9).macd > 0',
  );
  await editor.getByRole('textbox', { name: 'Fast length' }).fill('6');
  await press('Use expression');
  await expect(use).toBeHidden();
  await expect(page.getByRole('textbox', { name: 'Expression', exact: true })).toHaveValue(
    'macd(6, 30, 9).macd > 0',
  );
  await page.unrouteAll({ behavior: 'wait' });
});

test('LK13: the Schematic tab changes the chart’s expression, and Cancel changes nothing', async ({
  page,
}) => {
  await freshStart(page);
  const { use } = await openEditor(page, 'close > sma(20)');
  await use.click();
  await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
  const pane = page.getByRole('list', { name: /^Expr/ });
  await pane.getByRole('button', { name: /^Schematic: Expr/ }).click();
  const side = page.locator('#side-panel');
  const { editor, text, drawing } = partsOf(page);
  const shown = side.getByRole('group', { name: 'Schematic on AAPL' });
  const swap = async () => {
    await side.getByRole('button', { name: 'Edit rule' }).click();
    await drawing.getByRole('button', { name: 'Input 2 of close > sma(20)' }).click();
    await pick(page, 'ema');
    await expect(block(drawing, 'close > ema(9)')).toBeVisible();
  };
  await swap();
  await page.keyboard.press('Escape');
  await expect(editor).toBeHidden();
  await expect(block(shown, 'close > sma(20)')).toBeVisible();
  await swap();
  await text.fill('close > ema(9) and'); // not an expression: nothing is thrown away
  await use.click();
  await expect(editor.getByRole('alert').first()).toContainText('close > ema(9) and');
  await text.fill('close > ema(9)');
  await use.click();
  await expect(block(shown, 'close > ema(9)')).toBeVisible();
});

test('LK13: a copy of a watcher, one of its rows changed as a drawing, and the original paused', async ({
  page,
}) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  const list = async () =>
    (
      (await (await page.request.get('/api/alerts')).json()) as {
        alerts: { id: string; title: string; active: boolean; rule: unknown }[];
      }
    ).alerts.filter((a) => a.title.startsWith(LANES.title));
  try {
    await openTab(page, 'Alerts');
    await page.getByRole('tab', { name: 'Watchers' }).click();
    await page.getByRole('button', { name: `Schematic: ${LANES.title}` }).click();
    await page.locator('#side-panel').getByRole('button', { name: 'Edit a copy' }).click();
    const form = page.getByRole('dialog', { name: 'Edit a copy of a watcher' });
    await expect(form.getByRole('textbox', { name: 'Watcher name' })).toHaveValue(
      `${LANES.title} (copy)`,
    );
    await page.screenshot({ path: 'test-results/schematic-edit-copy.png' });
    await expectAccessible(page, 'Edit a copy');
    await form.getByRole('button', { name: 'Create watcher' }).click();
    await expect(form).toBeHidden();
    await expect
      .poll(async () => Object.fromEntries((await list()).map((a) => [a.title, a.active])))
      .toEqual({ [LANES.title]: false, [`${LANES.title} (copy)`]: true });
    const [one, two] = await list();
    expect(one?.rule).toEqual(two?.rule);
  } finally {
    for (const a of await list()) await page.request.delete(`/api/alerts/${a.id}`);
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});
