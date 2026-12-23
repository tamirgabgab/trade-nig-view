import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { expect, type Locator, type Page } from '@playwright/test';

/** Watchers that are state machines (LK14, LK15), for the specs, the demo and the guide's shots. */
const TEMPLATES = JSON.parse(
  readFileSync(join(import.meta.dirname, '../src/components/machineTemplates.json'), 'utf8'),
) as { id: string; machine: object }[];

/** Makes a watcher of AAPL's daily bars that is the template `id`'s machine; its id. */
export async function watchMachine(
  page: Page,
  id: string,
  { title = 'Steps', scope = {} }: { title?: string; scope?: object } = {},
): Promise<string> {
  const machine = TEMPLATES.find((t) => t.id === id)?.machine;
  const rule = { kind: 'watcher', filters: { groups: [] }, machine, interval: '1D', scope };
  const data = { symbol: 'AAPL', title, trigger: 'every', rule };
  const made = await page.request.post('/api/alerts', { data });
  expect(made.ok(), await made.text()).toBe(true);
  return ((await made.json()) as { id: string }).id;
}

/** A line of a machine's drawing: `1 0` is the first row of its first state. */
export const lineOf = (drawing: Locator, part: string): Locator =>
  drawing.locator(`[data-part="${part}"]`);

/** Pulls a row's arrow by its end to the state `to` and lets it go there. */
export async function pullArrow(
  page: Page,
  drawing: Locator,
  part: string,
  to: string,
): Promise<void> {
  await lineOf(drawing, part).scrollIntoViewIfNeeded();
  const [from, box] = await Promise.all([
    lineOf(drawing, part).locator('xpath=../span').boundingBox(),
    drawing.locator(`[data-state="${to}"]`).boundingBox(),
  ]);
  if (from === null || box === null) throw new Error(`no ${part} or ${to} on screen`);
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 5 });
  await page.mouse.up();
}
