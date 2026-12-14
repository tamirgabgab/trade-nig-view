import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';
import { TRADE } from './followUpTrade.ts';

// NT4 (ADR 0167). The e2e backend is offline, so nothing fires here (the backend's tests play the
// shadow trades); the first test saves a plan for real, the second answers /api/follow-ups itself.
test('NT4: a price alert keeps its own follow-up plan; the Follow-ups tab starts empty', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await page.keyboard.press('Alt+A');
  const dialog = page.getByRole('dialog', { name: 'Create alert on AAPL' });
  await dialog.getByRole('combobox', { name: 'Follow-up', exact: true }).selectOption('own');
  await dialog.getByRole('combobox', { name: 'Follow-up stop' }).selectOption('atr');
  await dialog.getByRole('button', { name: 'Create alert' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Created alert' })).toBeVisible();
  const alerts = (await (await page.request.get('/api/alerts')).json()) as {
    alerts: {
      id: string;
      follow_up?: { on: boolean; stop: { kind: string; value: number } | null };
    }[];
  };
  const made = alerts.alerts.at(-1);
  try {
    expect(made?.follow_up).toMatchObject({ on: true, stop: { kind: 'atr', value: 2 } });
    await page
      .getByRole('toolbar', { name: 'Sidebar widgets' })
      .getByRole('button', { name: 'Show alerts' })
      .click();
    await page.getByRole('tab', { name: 'Follow-ups' }).click();
    await expect(page.getByText(/No open follow-up/)).toBeVisible();
    await expect(page.getByText('No follow-up has closed yet.')).toBeVisible();
  } finally {
    // The e2e backend is shared: the specs after this one (scan, guide-coverage) see no alert.
    if (made !== undefined) await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('NT4: the Follow-ups tab shows a trade and its record; I took it records a decision', async ({
  page,
}) => {
  let decision: unknown = null;
  await page.route('**/api/follow-ups', async (route) => {
    const record = { alert_id: 'w1', title: TRADE.title, kind: 'watcher', n: 2, live: 1,
      fired_while_open: 0, too_few: true, minimum: 20, random_n: 0 }; // prettier-ignore
    const trade = decision === null ? TRADE : { ...TRADE, decision_id: 'd1' };
    await route.fulfill({ json: { trades: [trade], records: [record] } });
  });
  await page.route('**/api/follow-ups/t1/decision', async (route) => {
    decision = route.request().postDataJSON();
    await route.fulfill({ json: { ...TRADE, decision_id: 'd1' } });
  });
  await freshStart(page);
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show alerts' })
    .click();
  await page.getByRole('tab', { name: 'Follow-ups' }).click();
  const open = page.getByRole('region', { name: 'Open' });
  await expect(open).toContainText('Entry 231.20 · now 236.10 · +2.12% gross, +2.02% net, +1.00 R');
  await expect(open).toContainText('stop 226.58 · target 240.45');
  await expect(page.getByRole('region', { name: 'Records' })).toContainText(
    'Too few: 2 of the 20 closed trades',
  );
  await page.screenshot({ path: 'test-results/follow-ups.png' });
  await open.getByRole('button', { name: 'I took it: AAPL Moving averages lined up' }).click();
  const form = page.getByRole('region', { name: 'I took it: AAPL' });
  await expect(form.getByRole('spinbutton', { name: 'Entry' })).toHaveValue('231.2');
  await form.getByRole('spinbutton', { name: 'Your P(target before stop), %' }).fill('60');
  await form.getByRole('button', { name: 'Record as entered' }).click();
  await expect(open).toContainText('taken (in the journal)');
  expect(decision).toMatchObject({
    size: { symbol: 'AAPL', entry: 231.2, stop: 226.58, target: 240.45 },
    entered: true,
    confidence: 60,
  });
});
