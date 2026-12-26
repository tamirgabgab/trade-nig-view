import { readFile } from 'node:fs/promises';

import { expect, test, type Page } from '@playwright/test';

import { clearDrawings, freshStart, openDetails, openTab, reload } from './fixtures.ts';

/** The drawings the backend has for AAPL (the e2e backend starts empty). */
async function saved(page: Page) {
  const response = await page.request.get('/api/drawings/AAPL');
  return (await response.json()) as {
    revision: number;
    drawings: { type: string; points: { time: number; price: number }[] }[];
  };
}

test.beforeEach(async ({ page }) => {
  await clearDrawings(page); // another test may have left one
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('draw a trend line, reload, move it, delete it with Del', async ({ page }) => {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const at = (x: number, y: number) => ({ x: box.x + x, y: box.y + y });

  // Two clicks with the trend line tool (Alt+T).
  await page.keyboard.press('Alt+t');
  await expect(page.getByRole('button', { name: 'Trend line', exact: true })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await page.mouse.click(at(200, 300).x, at(200, 300).y);
  await page.mouse.move(at(500, 150).x, at(500, 150).y, { steps: 4 });
  await page.mouse.click(at(500, 150).x, at(500, 150).y);
  await expect(page.getByRole('toolbar', { name: 'Trend line toolbar' })).toBeVisible();
  await expect
    .poll(async () => (await saved(page)).drawings.map((d) => d.type))
    .toEqual(['trend_line']);
  const drawn = (await saved(page)).drawings[0]?.points ?? [];

  // Still there after a reload: select it again by clicking on it, then drag it up.
  await reload(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  const mid = at(350, 225);
  // The line is on the chart once the pointer over it says "move": the legend comes before.
  await expect(async () => {
    await page.mouse.move(mid.x, mid.y + 1);
    await page.mouse.move(mid.x, mid.y);
    await expect(page.getByTestId('chart-canvas')).toHaveCSS('cursor', 'move', { timeout: 200 });
  }).toPass();
  await page.mouse.down();
  await page.mouse.move(mid.x, mid.y - 40, { steps: 4 });
  await page.mouse.up();
  await expect(page.getByRole('toolbar', { name: 'Trend line toolbar' })).toBeVisible();
  await expect
    .poll(async () => (await saved(page)).drawings[0]?.points[0]?.price ?? 0)
    .toBeGreaterThan(drawn[0]?.price ?? Infinity);
  // Moving keeps the anchors' times (a vertical drag).
  expect((await saved(page)).drawings[0]?.points.map((p) => p.time)).toEqual(
    drawn.map((p) => p.time),
  );

  // Del deletes it (and offers Undo).
  await page.keyboard.press('Delete');
  await expect(page.getByRole('status').filter({ hasText: 'Removed Trend line' })).toBeVisible();
  await expect.poll(async () => (await saved(page)).drawings).toEqual([]);
});

test('draw a Fib retracement, reload, switch to 1W, then remove it from the trash menu', async ({
  page,
}) => {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const at = (x: number, y: number) => ({ x: box.x + x, y: box.y + y });

  // From a low to a high: a drag with the Fib retracement tool (Alt+F).
  await page.keyboard.press('Alt+f');
  const low = at(250, 320);
  const high = at(550, 120);
  await page.mouse.move(low.x, low.y);
  await page.mouse.down();
  await page.mouse.move(high.x, high.y, { steps: 6 });
  await page.mouse.up();
  await expect(page.getByRole('toolbar', { name: 'Fib retracement toolbar' })).toBeVisible();
  await expect
    .poll(async () => (await saved(page)).drawings.map((d) => d.type))
    .toEqual(['fib_retracement']);
  const drawn = await saved(page);
  await page.screenshot({ path: 'test-results/fib-1d.png' });

  // A reload and a switch to weekly bars keep the drawing as saved: same times and prices.
  await reload(page);
  await page.getByRole('button', { name: '1 week' }).click();
  await expect(page.getByLabel('Price legend')).toContainText('1W');
  await page.screenshot({ path: 'test-results/fib-1w.png' });
  expect((await saved(page)).drawings).toEqual(drawn.drawings);

  // The trash menu removes it after a confirmation that names it.
  await page.getByRole('button', { name: 'Remove objects' }).click();
  await page.getByRole('menuitem', { name: 'Remove 1 drawing…' }).click();
  const confirm = page.getByRole('alertdialog', { name: 'Remove all drawings?' });
  await confirm.getByRole('button', { name: 'Remove 1 drawing' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Removed 1 drawing' })).toBeVisible();
  await expect.poll(async () => (await saved(page)).drawings).toEqual([]);
});

/** Pick a tool from the measurement group's menu. */
async function pickMeasureTool(page: Page, name: string) {
  await page.getByRole('button', { name: 'Forecasting and measurement tools: all tools' }).click();
  await page.getByRole('menuitemradio', { name, exact: true }).click();
}

test('Return tool: two points, then the equivalent return per month', async ({ page }) => {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await pickMeasureTool(page, 'Return');
  await page.mouse.click(box.x + 200, box.y + 300);
  await page.mouse.move(box.x + 500, box.y + 150, { steps: 4 });
  await page.mouse.click(box.x + 500, box.y + 150);
  await expect
    .poll(async () => (await saved(page)).drawings.map((d) => d.type))
    .toEqual(['return_range']);

  // Its settings: the unit T of the equivalent return.
  await page.mouse.dblclick(box.x + 350, box.y + 225);
  const panel = page.getByRole('dialog', { name: /Return/ });
  await panel.getByLabel('Return per').selectOption('month');
  await expect
    .poll(async () => {
      const doc = (await saved(page)) as { drawings: { props?: { unit?: string } }[] };
      return doc.drawings[0]?.props?.unit;
    })
    .toBe('month');
});

test('Statistics tool: a range opens the panel with its return distribution', async ({ page }) => {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await pickMeasureTool(page, 'Statistics');
  await page.mouse.move(box.x + 150, box.y + 200);
  await page.mouse.down();
  await page.mouse.move(box.x + 600, box.y + 200, { steps: 6 });
  await page.mouse.up();
  await expect
    .poll(async () => (await saved(page)).drawings.map((d) => d.type))
    .toEqual(['stats_range']);

  const returns = page.getByRole('region', { name: 'Returns' });
  await expect(returns.getByRole('img', { name: /Histogram of the returns/ })).toBeVisible();
  await expect(returns.getByRole('row', { name: /Standard deviation/ })).toContainText('%');
  await expect(
    page
      .getByRole('region', { name: 'Curvature' })
      .getByRole('img', { name: /change of the returns/ }),
  ).toBeVisible();

  // Switching to simple open-to-close returns is saved on the drawing.
  await page.getByLabel('From').selectOption('open');
  await expect
    .poll(async () => {
      const doc = (await saved(page)) as { drawings: { props?: { basis?: string } }[] };
      return doc.drawings[0]?.props?.basis;
    })
    .toBe('open');
});

test('Volume profile: the tool saves a two-point range; the Structure menu shows the visible one', async ({
  page,
}) => {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await pickMeasureTool(page, 'Volume profile');
  await page.mouse.move(box.x + 150, box.y + 200);
  await page.mouse.down();
  await page.mouse.move(box.x + 600, box.y + 200, { steps: 6 });
  await page.mouse.up();
  await expect
    .poll(async () => (await saved(page)).drawings.map((d) => d.type))
    .toEqual(['volume_profile']);

  const structure = page.getByRole('button', { name: 'Structure', exact: true });
  await structure.click();
  const visible = page.getByRole('menuitemcheckbox', { name: 'Volume profile: visible range' });
  await visible.click();
  await structure.click();
  await expect(visible).toBeChecked();
  await page.keyboard.press('Escape');
  await page.screenshot({ path: 'test-results/volume-profile.png' });
});

test('Trade plan tool: entry, target and stop open the tab with the chances', async ({ page }) => {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await pickMeasureTool(page, 'Trade plan');
  // Entry in the middle of the history, the target up and 15-odd bars later, the stop below.
  await page.mouse.click(box.x + 300, box.y + 300);
  await page.mouse.move(box.x + 420, box.y + 220, { steps: 4 });
  await page.mouse.click(box.x + 420, box.y + 220);
  await page.mouse.move(box.x + 420, box.y + 350, { steps: 4 });
  await page.mouse.click(box.x + 420, box.y + 350);
  await expect
    .poll(async () => (await saved(page)).drawings.map((d) => d.type))
    .toEqual(['trade_plan']);

  await expect(page.getByRole('region', { name: 'Headline' })).toContainText('expected', {
    timeout: 30_000,
  });
  await openDetails(page);
  const chances = page.getByRole('table', { name: 'Plan chances' });
  await expect(chances.getByRole('row', { name: /Target first/ })).toContainText('%', {
    timeout: 30_000,
  });
  await expect(page.getByRole('table', { name: /Expected R by target and stop/ })).toBeVisible();
  await expect(page.getByRole('img', { name: /Reliability/ })).toBeVisible();
  await expect(page.getByText(/What happened:/)).toBeVisible(); // a plan drawn in the past
  await page.mouse.move(0, 0);
  await page.screenshot({ path: 'test-results/trade-plan.png' });

  // The risk % is saved on the drawing.
  await page.getByLabel('Risk %').fill('2');
  await page.getByLabel('Risk %').press('Enter'); // committed on Enter or blur
  await expect
    .poll(async () => {
      const doc = (await saved(page)) as { drawings: { props?: { risk_pct?: number } }[] };
      return doc.drawings[0]?.props?.risk_pct;
    })
    .toBe(2);
});

test('DT11, DT12: the Odds tab shows a model that does not beat the constant, its ranges and why', async ({
  page,
}) => {
  test.setTimeout(180_000);
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await pickMeasureTool(page, 'Trade plan');
  await page.mouse.click(box.x + 300, box.y + 300);
  await page.mouse.move(box.x + 420, box.y + 220, { steps: 4 });
  await page.mouse.click(box.x + 420, box.y + 220);
  await page.mouse.move(box.x + 420, box.y + 350, { steps: 4 });
  await page.mouse.click(box.x + 420, box.y + 350);
  await expect
    .poll(async () => (await saved(page)).drawings.map((d) => d.type))
    .toEqual(['trade_plan']);
  await page.getByRole('tab', { name: 'Odds' }).click();
  const odds = page.getByRole('tabpanel', { name: 'Odds' });
  await expect(odds.getByLabel('Meta-label model')).toHaveValue('');
  await odds.getByRole('button', { name: 'Run' }).click();
  // The e2e bars are a random walk: no source helps, and the tab says so.
  const card = odds.getByRole('region', { name: 'Headline' });
  await expect(card).toContainText('Does not beat the constant', { timeout: 120_000 });
  await expect(card).toContainText('P(target before stop), calibrated');
  const brier = odds.getByRole('table', { name: 'Odds Brier scores' });
  await expect(
    brier.getByRole('row', { name: /^Constant \(the base rate\) 0\.\d{3}/ }),
  ).toBeVisible();
  const sources = odds.getByRole('table', { name: 'Odds sources' });
  await expect(sources).toContainText('Left out: intraday bars only');
  await expect(odds.getByRole('img', { name: /Reliability/ })).toBeVisible();
  const ranges = odds.getByRole('table', { name: 'Odds ranges' });
  await expect(ranges.getByRole('row')).toHaveCount(9); // the header and 8 ranges
  await expect(ranges).toContainText('Normalised by volatility');
  // DT12: the why card: the terms add up to the log-odds, then what would change the decision,
  // a flip or "None in the range" with no number.
  const terms = odds.getByRole('table', { name: 'Odds terms' });
  await expect(terms.getByRole('row', { name: /^Intercept/ })).toBeVisible();
  await expect(terms.getByRole('row', { name: /^Log-odds, the sum/ })).toBeVisible();
  await expect(odds.getByRole('region', { name: 'Why this probability' })).toContainText(
    'before the calibration',
  );
  const searches = odds.getByRole('table', { name: 'Odds searches' });
  await expect(searches.getByRole('row', { name: /^Close, now/ })).toContainText(
    /None in the range|between/,
  );
  await expect(odds.getByRole('region', { name: 'What would change it' })).toContainText(
    'Each is searched alone',
  );
  // DT12 on Check: each limit's arithmetic and every rule, the passed ones too.
  await page.getByRole('tab', { name: 'Check' }).click();
  const size = page.getByRole('tabpanel', { name: 'Check' });
  const limits = size.getByRole('table', { name: 'Limit arithmetic' });
  await expect(limits.getByRole('row', { name: /^Max loss a trade/ })).toContainText(
    'the risk a unit',
    { timeout: 30_000 },
  );
  const rules = size.getByRole('table', { name: 'Check rules' });
  await expect(rules.getByRole('row', { name: /^Stop on the losing side Pass/ })).toBeVisible();
  await expect(size.getByRole('region', { name: 'How it is sized' })).toContainText(
    /the other kind would|none, /,
  );
});

test('DT13: a decision recorded in Check, with the Odds Run, in the Journal', async ({ page }) => {
  test.setTimeout(180_000);
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await pickMeasureTool(page, 'Trade plan');
  await page.mouse.click(box.x + 300, box.y + 300);
  await page.mouse.move(box.x + 420, box.y + 220, { steps: 4 });
  await page.mouse.click(box.x + 420, box.y + 220);
  await page.mouse.move(box.x + 420, box.y + 350, { steps: 4 });
  await page.mouse.click(box.x + 420, box.y + 350);
  await expect
    .poll(async () => (await saved(page)).drawings.map((d) => d.type))
    .toEqual(['trade_plan']);
  await page.getByRole('tab', { name: 'Odds' }).click();
  const odds = page.getByRole('tabpanel', { name: 'Odds' });
  await odds.getByRole('button', { name: 'Run' }).click();
  await odds.getByRole('table', { name: 'Odds ranges' }).waitFor({ timeout: 120_000 });
  await page.getByRole('tab', { name: 'Check' }).click();
  const size = page.getByRole('tabpanel', { name: 'Check' });
  const record = size.getByRole('region', { name: 'Record decision' });
  // The Odds Run is of this drawing and bar, but the drawing's entry is an older bar: only an
  // origin on the last bar is the model's p now, so it is left out with its reason (DT16, DT-D4;
  // the frozen p itself: RecordDecision.test.tsx, test_journal.py).
  await expect(record).toContainText(
    "DT11’s probability: none (the drawing's entry is not the last closed bar)",
    { timeout: 30_000 },
  );
  await expect(record.getByRole('button', { name: 'Record as entered' })).toBeDisabled();
  await record.getByLabel(/Your P\(target before stop\)/).fill('65');
  await record.getByLabel('Note').fill('e2e decision');
  await record.getByRole('button', { name: 'Record as entered' }).click();
  await expect(record.getByRole('status')).toContainText('Recorded as entered');

  await page.getByRole('tab', { name: 'Journal' }).click();
  const journal = page.getByRole('tabpanel', { name: 'Journal' });
  const item = journal
    .getByRole('list', { name: 'Recorded decisions' })
    .getByRole('listitem')
    .filter({ hasText: 'e2e decision' });
  await expect(item).toContainText('Entered at your 65.00%.');
  await expect(item).toContainText("DT11: none (the drawing's entry is not the last closed bar)");
  await expect(item).toContainText('Open'); // the e2e bars end before now
  // Under the minimums: no number.
  const briers = journal.getByRole('table', { name: 'Brier scores' });
  await expect(briers.getByRole('row', { name: /^You, all/ })).toContainText('Not enough yet');
  await expect(journal.getByRole('img', { name: /Your reliability/ })).toBeVisible();
  await expect(journal.getByRole('table', { name: 'Decisions by the rules' })).toBeVisible();
  // Void keeps it listed, with its reason; a note adds a line.
  await item.getByRole('button', { name: 'Add a note' }).click();
  await item.getByLabel('Note').fill('later thought');
  await item.getByRole('button', { name: 'Add it' }).click();
  await expect(item).toContainText('Later: later thought');
  await item.getByRole('button', { name: 'Void it' }).click();
  await item.getByLabel(/Why it is void/).fill('e2e test');
  await item.getByRole('button', { name: 'Void it' }).click();
  await expect(item).toContainText('Void: e2e test');
  await expect(item.getByRole('button', { name: 'Void it' })).toHaveCount(0);
});

test('U3: patterns, icons, the eraser and the zoom-in box', async ({ page }) => {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const at = (x: number, y: number) => [box.x + box.width * x, box.y + box.height * y] as const;

  // An ABCD from the Patterns flyout: four clicks.
  await page.getByRole('button', { name: 'Patterns: all tools' }).click();
  await page.getByRole('menuitemradio', { name: 'ABCD pattern', exact: true }).click();
  for (const [x, y] of [
    [0.2, 0.6],
    [0.3, 0.3],
    [0.4, 0.5],
    [0.5, 0.2],
  ] as const)
    await page.mouse.click(...at(x, y));
  // A flag from the Icons flyout: one click.
  await page.getByRole('button', { name: 'Icons: all tools' }).click();
  await page.getByRole('menuitemradio', { name: 'Flag' }).click();
  await page.mouse.click(...at(0.7, 0.4));
  await openTab(page, 'Object tree');
  const objects = page.getByRole('region', { name: 'Object tree' });
  await expect(objects).toContainText('ABCD pattern');
  await expect(objects).toContainText('Icon');

  // The eraser removes the icon under the click (Undo offered), and stays on.
  await page.getByRole('button', { name: /^Eraser/ }).click();
  await page.mouse.click(...at(0.7, 0.4));
  await expect(objects).not.toContainText('Icon');
  await page.keyboard.press('Escape');

  // Zoom in: a dragged box takes over the price axis (auto-fit turns off).
  await page.getByRole('button', { name: /^Zoom in/ }).click();
  await page.mouse.move(...at(0.3, 0.3));
  await page.mouse.down();
  await page.mouse.move(...at(0.6, 0.6), { steps: 5 });
  await page.mouse.up();
  await expect(page.getByRole('button', { name: 'Auto-fit price scale' })).toHaveAttribute(
    'aria-pressed',
    'false',
  );
});

/** The bytes of the camera menu's PNG. */
async function png(page: Page): Promise<Buffer> {
  await page.getByRole('button', { name: 'Take a snapshot' }).click();
  const download = page.waitForEvent('download');
  await page.getByRole('menuitem', { name: 'Download PNG' }).click();
  return readFile(await (await download).path());
}

test('the PNG holds the drawings', async ({ page }) => {
  // The camera button is in the bar from 1440 px.
  await page.setViewportSize({ width: 1440, height: 800 });
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const before = await png(page);
  expect((await png(page)).equals(before)).toBe(true); // stable with no change

  await page.mouse.click(box.x + 10, box.y + 10);
  await page.keyboard.press('Alt+h');
  await page.mouse.click(box.x + 300, box.y + 200);
  await expect.poll(async () => (await saved(page)).drawings.length).toBe(1);
  const toolbar = page.getByRole('toolbar', { name: 'Horizontal line toolbar' });
  await expect(toolbar).toBeVisible();
  const selected = await png(page);
  expect(selected.equals(before)).toBe(false);

  // The selection's handles are not part of the image.
  await page.mouse.click(box.x + 10, box.y + 10);
  await expect(toolbar).toBeHidden();
  expect((await png(page)).equals(selected)).toBe(true);
});
