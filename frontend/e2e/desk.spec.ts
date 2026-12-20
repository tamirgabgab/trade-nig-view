import { expect, test, type Page } from '@playwright/test';

import { scanOf } from './deskScan.ts';
import { clearDrawings, freshStart, openTab, price } from './fixtures.ts';

// DT14 (ADR 0135): the scan's row is deskScan.ts's (the e2e bars end before today); everything
// after it (the exit rules, the History Run, the size, the check, the alerts and the journal) is
// the real backend.
async function saved(page: Page) {
  const response = await page.request.get('/api/drawings/AAPL');
  return (await response.json()) as {
    drawings: { type: string; points: { time: number; price: number }[] }[];
  };
}

test.beforeEach(async ({ page }) => {
  await clearDrawings(page);
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('DT14: one trade on the Desk, from the scan to the journal', async ({ page }) => {
  test.setTimeout(240_000);
  const { side, bar, body } = scanOf();
  await page.route('**/api/scan/orb', async (route) => {
    await route.fulfill({ json: body });
  });
  await openTab(page, 'Desk');
  const steps = page.getByRole('list', { name: 'Desk steps' });
  // By the step's title: while the scan loads, Trigger's reason says "Scanning" too.
  const step = (name: string) =>
    steps
      .getByRole('listitem')
      .filter({ has: page.getByRole('heading', { name: new RegExp(`^${name}`) }) });
  const open = async (name: string) => {
    await step(name)
      .getByRole('button', { name: new RegExp(`^${name}`) })
      .click();
    return step(name).getByRole('group', { name });
  };
  await expect(steps.getByRole('listitem')).toHaveCount(11);

  // The scan and its trigger are facts of the scan's row; with no drawing the rest is missing.
  await expect(step('Scan')).toContainText('Done');
  await expect(step('Scan')).toContainText('AAPL is in the scan: it matched the rule');
  await expect(step('Trigger')).toContainText('Matched the rule');
  await expect(step('Exits')).toContainText('Missing');
  await expect(step('Exits')).toContainText('Draw the plan first');

  // Draw the plan: 5m, the entry at the row's close, the stop and target from the exit rules.
  const trigger = await open('Trigger');
  await expect(trigger).toContainText(`last close ${price(bar.close)}, 10 s old`);
  await trigger.getByRole('button', { name: 'Draw the plan' }).click();
  await expect(
    page.getByRole('status').filter({ hasText: `Drawn on 5m: ${side} from ${price(bar.close)}` }),
  ).toBeVisible();
  await expect
    .poll(async () => (await saved(page)).drawings.map((d) => d.type))
    .toEqual(['trade_plan']);
  const [entry, target, stop] = (await saved(page)).drawings[0]?.points ?? [];
  expect(entry).toEqual({ time: bar.time, price: bar.close });
  // The target at Settings' 2 R of the rule's stop.
  const risk = Math.abs((entry?.price ?? 0) - (stop?.price ?? 0));
  expect(Math.abs((target?.price ?? 0) - bar.close)).toBeCloseTo(2 * risk, 2);
  await expect(step('Exits')).toContainText('The stop and the target stand');
  await page.screenshot({ path: 'test-results/desk-drawn.png' });

  // The 5m fixture is under a month long, so its History Run has no volatility to measure in:
  // the step says the Run failed, and the desk records nothing without one.
  const history = await open('Setup history and session clock');
  await history.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(step('Setup history')).toContainText('The History Run failed', { timeout: 60_000 });
  // The endpoint's reason and its fix, for this drawing's Run (DT16).
  await expect(step('Setup history')).toContainText('about a month of bars before the entry');
  await expect(step('Setup history')).toContainText('Missing');
  const journal = await open('Record in the journal');
  const record = journal.getByRole('region', { name: 'Record decision' });
  await record.getByLabel(/Your P\(target before stop\)/).fill('40');
  await record.getByLabel('Note').fill('desk e2e');
  await expect(record.getByRole('button', { name: 'Record as skipped' })).toBeDisabled();
  await expect(record).toContainText('The desk asks for a History Run on this drawing first');

  // The size and the check are the Check tab's own.
  const size = await open('Size and evidence');
  await expect(size.getByRole('table', { name: 'Sizing limits' })).toBeVisible({ timeout: 30_000 });
  const check = await open('Pre-trade check');
  await expect(check.getByRole('region', { name: 'Check', exact: true })).toContainText(
    /PASS|BLOCK/,
  );
  await page.screenshot({ path: 'test-results/desk-check.png' });

  // The plan's alerts are armed at the drawing's prices; a moved drawing leaves them stale.
  const alerts = await open('Alerts from the plan');
  await alerts.getByRole('button', { name: 'Alert my plan' }).click();
  await expect(step('Alerts from the plan')).toContainText('The stop and the target are armed');
  const exits = await open('Exits');
  await exits.getByLabel('Stop rule').selectOption('percent');
  await exits.getByRole('button', { name: 'Apply to the drawing' }).click();
  await expect(step('Alerts from the plan')).toContainText('Stale');
  await expect(step('Alerts from the plan')).toContainText('at other prices');

  // Settings › Day trading › Desk: without the condition the desk records as the tab does. The
  // walk ends at the journal, never at a broker.
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Day trading' }).click();
  await settings
    .getByRole('checkbox', { name: 'Require a History Run before a decision' })
    .uncheck();
  await page.keyboard.press('Escape');
  const last = await open('Record in the journal');
  const decision = last.getByRole('region', { name: 'Record decision' });
  await decision.getByLabel(/Your P\(target before stop\)/).fill('40');
  await decision.getByLabel('Note').fill('desk e2e');
  await decision.getByRole('button', { name: 'Record as skipped' }).click();
  await expect(decision.getByRole('status')).toContainText('Recorded as skipped');
  await expect(step('Record in the journal')).toContainText(
    'A decision on this drawing is in the journal, since its entry bar',
  );
  await page.screenshot({ path: 'test-results/desk-recorded.png' });

  // The e2e backend is shared: the decision is voided and the alerts go.
  const item = last
    .getByRole('list', { name: 'Recorded decisions' })
    .getByRole('listitem')
    .filter({ hasText: 'desk e2e' });
  await item.getByRole('button', { name: 'Void it' }).click();
  await item.getByLabel(/Why it is void/).fill('e2e test');
  await item.getByRole('button', { name: 'Void it' }).click();
  await expect(item).toContainText('Void: e2e test');
  const made = (await (await page.request.get('/api/alerts')).json()) as {
    alerts: { id: string }[];
  };
  for (const a of made.alerts) await page.request.delete(`/api/alerts/${a.id}`);
});

test('DT14: a Run that is not of this drawing is stale on the Desk, and done again after a Run', async ({
  page,
}) => {
  test.setTimeout(240_000);
  // A plan drawn by hand on the daily chart, where the fixture has the history a Run needs.
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  await page.getByRole('button', { name: 'Forecasting and measurement tools: all tools' }).click();
  await page.getByRole('menuitemradio', { name: 'Trade plan', exact: true }).click();
  await page.mouse.click(box.x + 300, box.y + 300);
  await page.mouse.move(box.x + 420, box.y + 220, { steps: 4 });
  await page.mouse.click(box.x + 420, box.y + 220);
  await page.mouse.move(box.x + 420, box.y + 350, { steps: 4 });
  await page.mouse.click(box.x + 420, box.y + 350);
  await expect
    .poll(async () => (await saved(page)).drawings.map((d) => d.type))
    .toEqual(['trade_plan']);
  await openTab(page, 'Desk');
  const steps = page.getByRole('list', { name: 'Desk steps' });
  // By the step's title: while the scan loads, Trigger's reason says "Scanning" too.
  const step = (name: string) =>
    steps
      .getByRole('listitem')
      .filter({ has: page.getByRole('heading', { name: new RegExp(`^${name}`) }) });
  const open = async (name: string) => {
    await step(name)
      .getByRole('button', { name: new RegExp(`^${name}`) })
      .click();
    return step(name).getByRole('group', { name });
  };
  await expect(step('Setup history')).toContainText('No History Run on this drawing');
  const history = await open('Setup history and session clock');
  await history.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(step('Setup history')).toContainText('The History Run is of this drawing', {
    timeout: 120_000,
  });
  // The Run feeds the size's Kelly while the drawing is the one it ran on.
  const size = await open('Size and evidence');
  await expect(size.getByRole('region', { name: 'Limits' })).toContainText(
    /Kelly at the hit rate|Kelly: Off|of the firings hit neither/,
    { timeout: 30_000 },
  );
  await expect(size.getByRole('region', { name: 'Limits' })).not.toContainText(
    'no History Run on this drawing',
  );
  // The exit rules move the stop: the Run was of another drawing, so it is stale and feeds nothing.
  const exits = await open('Exits');
  await exits.getByLabel('Stop rule').selectOption('percent');
  await exits.getByRole('button', { name: 'Apply to the drawing' }).click();
  await expect(step('Setup history')).toContainText('Stale');
  await expect(step('Setup history')).toContainText('The drawing moved since the History Run');
  const sizeAfter = await open('Size and evidence');
  await expect(sizeAfter.getByRole('region', { name: 'Limits' })).toContainText(
    'no History Run on this drawing',
    { timeout: 30_000 },
  );
  await page.screenshot({ path: 'test-results/desk-stale.png' });
  const again = await open('Setup history and session clock');
  await again.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(step('Setup history')).toContainText('The History Run is of this drawing', {
    timeout: 120_000,
  });
  await expect(step('Setup history')).not.toContainText('Stale');
});
