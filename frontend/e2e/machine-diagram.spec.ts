import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { expect, type Locator, type Page, test } from '@playwright/test';

import { expectAccessible, freshStart } from './fixtures.ts';

// LK15 (ADR 0242): a state machine as a drawing, its lane and its counts over the history.

const HERE = dirname(fileURLToPath(import.meta.url));
const TEMPLATES = JSON.parse(
  readFileSync(join(HERE, '../src/components/machineTemplates.json'), 'utf8'),
) as { id: string; label: string; machine: object }[];

/** A watcher of the template `id`'s machine. */
async function watch(page: Page, id: string, scope: object = {}) {
  const machine = TEMPLATES.find((t) => t.id === id)?.machine;
  const rule = { kind: 'watcher', filters: { groups: [] }, machine, interval: '1D', scope };
  const data = { symbol: 'AAPL', title: 'Steps', trigger: 'every', rule };
  const made = await page.request.post('/api/alerts', { data });
  expect(made.ok(), await made.text()).toBe(true);
}

/** A line of a drawing: `1 0`, the first row of its first state. */
const line = (drawing: Locator, part: string) => drawing.locator(`[data-part="${part}"]`);
/** The number at a line's right end. */
const count = async (drawing: Locator, part: string) =>
  Number((await line(drawing, part).locator('span').last().textContent())?.replace(',', ''));

test.afterEach(async ({ page }) => {
  const { alerts } = (await (await page.request.get('/api/alerts')).json()) as {
    alerts: { id: string }[];
  };
  for (const { id } of alerts) await page.request.delete(`/api/alerts/${id}`);
});

test('LK15: a machine on a bar and over the history, and its states as a lane', async ({
  page,
}) => {
  await freshStart(page);
  await watch(page, 'breakout_pullback', { universe: 'trading' });
  await page.keyboard.press('Alt+Shift+8');
  const row = page
    .getByRole('region', { name: 'Watch board rows' })
    .getByRole('row')
    .filter({ hasText: 'AAPL' });
  await row.getByRole('button', { name: 'Schematic: Steps on AAPL' }).click();

  const panel = page.locator('#side-panel');
  const drawing = panel.getByRole('group', { name: 'State machine on AAPL' });
  await expect(panel.getByText(/^Counted on AAPL: 6,500 closed bars/)).toBeVisible();
  // Every way into a state is a way out of another: the drawing's numbers and the table's agree.
  const often = panel.getByRole('table', { name: /How often/ });
  const entered = async (state: string) => {
    const cells = often.getByRole('row').filter({ hasText: state }).getByRole('cell');
    return Number((await cells.first().textContent())?.replace(',', ''));
  };
  expect(await count(drawing, '0 0')).toBe(await entered('Breakout'));
  expect(await count(drawing, '1 0')).toBe(await entered('Pullback'));
  expect(await count(drawing, '2 0')).toBe(await entered('Continuation'));
  const back = ['1 limit', '2 limit', '3 limit', 'cancel'].map((part) => count(drawing, part));
  expect((await Promise.all(back)).reduce((a, b) => a + b)).toBe(await entered('Idle'));
  await expectAccessible(page, 'a state machine in the Schematic tab');

  // Under the crosshair: a bar on which it stepped says by which row, and the state follows.
  const chart = page.getByTestId('chart-canvas');
  const box = await chart.boundingBox();
  if (box === null) throw new Error('no chart');
  const step = panel.getByText(/^Entered on this bar from/);
  for (let x = box.width - 90; x > 40 && !(await step.isVisible()); x -= 5)
    await page.mouse.move(box.x + x, box.y + 100);
  await expect(step).toBeVisible();
  await expect(drawing.locator('[aria-current="true"]')).toContainText('entered now');

  // What followed, on every symbol the watcher reads.
  await panel.getByRole('combobox', { name: 'Symbols' }).selectOption('every');
  await panel.getByRole('button', { name: 'Measure what followed' }).click();
  await expect(panel.getByText('Long on the trading universe:')).toBeVisible();
  await expect(panel.getByText(/12 of 12 symbols/)).toBeVisible();

  // Its lane under the chart: the state's name, the same as the drawing's.
  await page.keyboard.press('Alt+Shift+8');
  await row.getByRole('button', { name: 'Logic analyzer: Steps on AAPL' }).click();
  const lane = page.getByRole('region', { name: 'Logic analyzer' }).locator('[data-lane]');
  await expect(lane).toHaveCount(1);
  await expect(lane.locator('[data-state]')).toHaveText(/^(Idle|Breakout|Pullback|Continuation)$/);
});

test('LK15: a copy of it is edited in its drawing: an arrow pulled to another state', async ({
  page,
}) => {
  await freshStart(page);
  await watch(page, 'breakout_pullback');
  await page.keyboard.press('Alt+Shift+8');
  await page.getByRole('button', { name: 'Schematic: Steps on AAPL' }).click();
  await page.locator('#side-panel').getByRole('button', { name: 'Edit a copy' }).click();
  const dialog = page.getByRole('dialog', { name: 'Edit a copy of a watcher' });
  const drawing = dialog.getByRole('group', { name: 'State machine' });
  await expect(line(drawing, '1 0')).toContainText('148');

  // The row's end is taken, and let go on another state: there its arrow leads.
  const pull = async (part: string, to: string) => {
    await line(drawing, part).scrollIntoViewIfNeeded();
    const [from, box] = await Promise.all([
      line(drawing, part).locator('xpath=../span').boundingBox(),
      drawing.locator(`[data-state="${to}"]`).boundingBox(),
    ]);
    if (from === null || box === null) throw new Error(`no ${part} or ${to} on screen`);
    await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 5 });
    await page.mouse.up();
  };
  const target = dialog.getByRole('combobox', { name: 'State 2 row 1 goes to' });
  await pull('2 0', '0');
  await expect(target).toHaveValue('0');
  await expect(dialog.getByText('No counts yet. Continuation: nothing goes to it')).toBeVisible();
  await pull('2 0', '3');
  await expect(target).toHaveValue('3');
  await expect(line(drawing, '1 0')).toContainText('148');

  // A row that is new: pulled from “Add a row”, it leads there and waits for its condition.
  await pull('3 add', '2');
  await expect(dialog.getByRole('combobox', { name: 'State 3 row 1 goes to' })).toHaveValue('2');
  const when = dialog.getByRole('textbox', { name: 'State 3 row 1 condition' });
  await expect(when).toBeFocused();
  await when.fill('low < @top');
  await expect(line(drawing, '3 0')).toContainText(/\d+$/); // counted
  await expectAccessible(page, 'the state machine form with its drawing');
});
