import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
});

test('planner: a withdrawal plan tracked against the balances put down (TY10)', async ({
  page,
}) => {
  // One Simulate and three runs from today: slower on CI's Windows.
  test.setTimeout(120_000);
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Market' }).click();
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();

  // Nothing tracked yet: the tab says how to start.
  await planner.getByRole('tab', { name: 'Track' }).click();
  const track = planner.getByRole('tabpanel', { name: 'Track' });
  await track.getByRole('button', { name: 'Go to Withdraw' }).click();

  // Ten years of 6,000 a month from 1,000,000 of AAPL, simulated, then tracked.
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  await withdraw.getByLabel('Starts on', { exact: true }).fill('15/01/2010');
  await withdraw.getByLabel('Starts on', { exact: true }).blur();
  await withdraw.getByLabel('Amount ₪ a month, net').fill('6000');
  await withdraw.getByRole('button', { name: 'Track this plan' }).click();
  const naming = page.getByRole('dialog', { name: 'Track this plan' });
  await naming.getByRole('textbox', { name: 'Name' }).fill('E2E plan');
  await naming.getByRole('button', { name: 'Track plan' }).click();
  await expect(track).toBeVisible({ timeout: 60_000 });
  await expect(track.getByText(/^Nothing put down yet: the plan lasted in/)).toBeVisible({
    timeout: 60_000,
  });
  await expect(
    track.getByRole('img', { name: /^The balance after each month's withdrawal over/ }),
  ).toBeVisible();

  // A year later the account holds what it started with.
  await track.getByRole('spinbutton', { name: 'Month' }).fill('12');
  await expect(track.getByText(/^On 15\/01\/2011: the balance after/)).toBeVisible();
  await track.getByRole('spinbutton', { name: 'Balance ₪' }).fill('1000000');
  await track.getByRole('button', { name: 'Save balance' }).click();
  await expect(
    track.getByText(/^On 15\/01\/2011, month 12 of \d+, the balance is at percentile \d+/),
  ).toBeVisible({ timeout: 60_000 });
  const balances = track.getByRole('table', { name: 'The balances put down' });
  await expect(balances.getByRole('row').nth(1)).toContainText('1215/01/2011₪1,000,000.00Typed');
  const card = (label: string) =>
    track.locator('dl').getByText(label, { exact: true }).locator('..');
  await expect(card('Lasts from today')).toContainText('%');
  await expect(card('Paid that month')).toContainText('₪');

  // The balance taken back, then the plan deleted after its question.
  await track.getByRole('button', { name: 'Delete month 12' }).click();
  await expect(track.getByText(/^Nothing put down yet/)).toBeVisible({ timeout: 60_000 });
  await track.getByRole('button', { name: 'Delete plan' }).click();
  await page.getByRole('button', { name: 'Delete E2E plan' }).click();
  await expect(track.getByRole('button', { name: 'Go to Withdraw' })).toBeVisible();
});
