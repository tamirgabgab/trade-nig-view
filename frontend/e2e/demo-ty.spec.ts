import { expect, test, type Page } from '@playwright/test';

import { demoStep, RECORDING, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase TY's demo, a pilot (OP3): one or two steps of a round each, those the screen shows whole
 * on the E2E data. A step that says the numbers are the same as before the round is not here: a
 * video cannot show it. `scripts/demo-videos TY` records it.
 */

test.afterEach(saveDemo);

const views = (page: Page) => page.getByRole('navigation', { name: 'Views' });

async function plannerOnAapl(page: Page) {
  await views(page).getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Market' }).click();
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  return planner;
}

test('a resampled copy of a symbol (TY5)', async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await page.keyboard.press('s');
  await page
    .getByRole('dialog', { name: 'Symbol search' })
    .getByRole('button', { name: 'New synthetic symbol…' })
    .click();
  const dialog = page.getByRole('dialog', { name: 'New synthetic symbol' });
  await dialog.getByLabel('Kind').selectOption('shuffle');
  await dialog.getByLabel('Source').selectOption('AAPL');
  const method = dialog.getByLabel('Method');

  await demoStep(
    page,
    '1574',
    'Method: four ways, each explained; a permutation keeps the total return',
    async () => {
      const hints = {
        permutation: 'every move once, so it ends where the source ends',
        iid: 'Each unit is drawn with replacement',
        blocks: 'Blocks of this many units are drawn with replacement',
        stationary: 'Blocks of a random length',
      };
      await expect(method.getByRole('option')).toHaveCount(4);
      for (const [id, hint] of Object.entries(hints)) {
        await method.selectOption(id);
        await expect(dialog.getByText(hint)).toBeVisible();
      }
      await method.selectOption('permutation');
      const total = dialog
        .getByRole('region', { name: 'Preview' })
        .getByRole('row', { name: /Total return/ })
        .getByRole('cell');
      // The source, then the copy: debounced, it shows the last method's until it updates.
      await expect(total.nth(0)).toHaveText(/\d/);
      await expect(total.nth(1)).toHaveText((await total.nth(0).textContent()) ?? '');
    },
  );

  await demoStep(
    page,
    '1575',
    'Unit: Week sets the block to 4 weeks, Month to 3, Day to 21',
    async () => {
      const unit = dialog.getByLabel('Unit');
      const block = dialog.getByLabel('Block');
      await unit.selectOption('week');
      await expect(block).toHaveValue('4');
      await expect(dialog.getByRole('region', { name: 'Preview' })).toContainText(/weeks/);
      await unit.selectOption('month');
      await expect(block).toHaveValue('3');
      await unit.selectOption('day');
      await expect(block).toHaveValue('21');
    },
  );
  await dialog.getByRole('button', { name: 'Cancel' }).click();
});

test('the Planner: a target balance, a crisis first, four options, the waterfall', async ({
  page,
}) => {
  test.setTimeout(RECORDING ? 900_000 : 120_000);
  await freshStart(page);
  const planner = await plannerOnAapl(page);

  await demoStep(
    page,
    '1585',
    'Withdraw: What is above a target balance, its seven fields and its note',
    async () => {
      await planner.getByRole('tab', { name: 'Withdraw' }).click();
      const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
      await withdraw.getByLabel('Withdrawal rule').selectOption('target');
      for (const label of [
        'Target balance ₪',
        'Least ₪ a month',
        'Most ₪ a month',
        'Injection cap ₪ a month',
        'Floor ₪',
        'Rises with the CPI',
        'Decide every month',
      ]) {
        await expect(withdraw.getByLabel(label, { exact: true })).toBeVisible();
      }
      await expect(
        withdraw.getByText(/a twelfth of what the account holds above the target/),
      ).toBeVisible();
      await expect(withdraw.getByLabel('Amount ₪ a month, net')).toHaveCount(0);
      await expect(withdraw.getByLabel('Sold % a year')).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '1617',
    'A crisis first: None, the US and Israeli crises, A window of my own; the unplayable greyed',
    async () => {
      await planner.getByRole('tab', { name: 'Compare' }).click();
      const compare = planner.getByRole('tabpanel', { name: 'Compare' });
      const crisis = compare.getByLabel('A crisis first');
      const options = crisis.getByRole('option');
      await expect(options.first()).toHaveText('None');
      await expect(options.last()).toHaveText('A window of my own');
      await expect(options).toHaveCount(12);
      await expect(crisis.getByRole('option', { name: /^US / })).toHaveCount(6);
      await expect(crisis.getByRole('option', { name: /^Israel / })).toHaveCount(4);
      // One that starts before a series of the plan: greyed, with the series and its first month.
      await expect(
        crisis.getByRole('option', {
          name: /^US 2000-02: the dot-com crash \(AAPL starts 12\/2001/,
        }),
      ).toHaveJSProperty('disabled', true);
    },
  );

  await demoStep(
    page,
    '1639',
    'Add an option: C the same as A, three and then four options; the button off at four',
    async () => {
      await planner.getByRole('tab', { name: 'Market' }).click();
      const market = planner.getByRole('tabpanel', { name: 'Market' });
      const add = market.getByRole('button', { name: 'Add an option' });
      await add.click();
      await expect(market.getByLabel('Option C is the same as option A')).toBeChecked();
      await planner.getByRole('tab', { name: 'Compare' }).click();
      await expect(
        planner.getByRole('heading', { name: 'Planner: compare three options' }),
      ).toBeVisible();
      await planner.getByRole('tab', { name: 'Market' }).click();
      await add.click();
      await planner.getByRole('tab', { name: 'Compare' }).click();
      await expect(
        planner.getByRole('heading', { name: 'Planner: compare four options' }),
      ).toBeVisible();
      await planner.getByRole('tab', { name: 'Market' }).click();
      await expect(add).toBeDisabled();
      for (const tab of ['Apartment', 'Withdraw']) {
        await planner.getByRole('tab', { name: tab }).click();
        await expect(
          planner
            .getByRole('tabpanel', { name: tab })
            .getByRole('button', { name: 'Add an option' }),
        ).toBeVisible();
      }
    },
  );

  await demoStep(
    page,
    '1641',
    'Remove D, then C: back on A; C added again is a copy of A',
    async () => {
      await planner.getByRole('tab', { name: 'Market' }).click();
      const market = planner.getByRole('tabpanel', { name: 'Market' });
      const edited = market.getByRole('radiogroup', { name: 'Option being edited' });
      await market.getByLabel('Option C is the same as option A').uncheck();
      await edited.getByLabel('Option C').check();
      await market.getByRole('button', { name: 'Remove option D' }).click();
      await market.getByRole('button', { name: 'Remove option C' }).click();
      await expect(market.getByRole('button', { name: /^Remove option/ })).toHaveCount(0);
      await expect(edited.getByLabel('Option A')).toBeChecked();
      await market.getByRole('button', { name: 'Add an option' }).click();
      await expect(market.getByLabel('Option C is the same as option A')).toBeChecked();
      await market.getByRole('button', { name: 'Remove option C' }).click();
    },
  );

  await demoStep(
    page,
    '1663',
    'Compare: Where the end value comes from, Values and Steps, a row a step',
    async () => {
      await planner.getByRole('tab', { name: 'Compare' }).click();
      const compare = planner.getByRole('tabpanel', { name: 'Compare' });
      await compare.getByRole('button', { name: 'Compare', exact: true }).click();
      await expect(
        compare.getByRole('heading', { name: 'Where the end value comes from' }),
      ).toBeVisible({
        timeout: 30_000,
      });
      await expect(compare.getByLabel('Values', { exact: true })).toHaveValue('real');
      await expect(compare.getByLabel('Steps', { exact: true })).toHaveValue('detailed');
      const waterfall = compare.getByRole('img', {
        name: /^From the money put in to the end value: /,
      });
      for (const row of ['Own money', 'Purchase tax', 'Interest', 'Appreciation', 'Inflation']) {
        await expect(waterfall).toContainText(row);
      }
    },
  );
});

test('the Planner: a withdrawal plan tracked against its balances (TY10)', async ({ page }) => {
  test.setTimeout(RECORDING ? 900_000 : 120_000);
  await freshStart(page);
  const planner = await plannerOnAapl(page);
  const track = planner.getByRole('tabpanel', { name: 'Track' });
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  const button = withdraw.getByRole('button', { name: 'Track this plan' });
  const card = (label: string) =>
    track.locator('dl').getByText(label, { exact: true }).locator('..');

  await demoStep(page, '1688', 'Track: what the tab answers, and Go to Withdraw', async () => {
    await planner.getByRole('tab', { name: 'Track' }).click();
    await expect(track.getByText(/How a withdrawal plan is doing against reality/)).toBeVisible();
    await track.getByRole('button', { name: 'Go to Withdraw' }).click();
    await expect(withdraw).toBeVisible();
  });

  await demoStep(
    page,
    '1689',
    'Track this plan is greyed for a target decided every month, and says why',
    async () => {
      await withdraw.getByLabel('Withdrawal rule').selectOption('target');
      await withdraw.getByLabel('Decide every month', { exact: true }).check();
      await expect(button).toBeDisabled();
      await expect(button).toHaveAttribute(
        'title',
        /A target decided every month cannot be tracked/,
      );
      await withdraw.getByLabel('Withdrawal rule').selectOption('guardrails');
      await expect(button).toBeEnabled();
    },
  );

  await demoStep(
    page,
    '1690',
    'Track this plan: named, saved with its fan, and shown on the Track tab',
    async () => {
      await withdraw.getByLabel('Starts on', { exact: true }).fill('15/01/2010');
      await withdraw.getByLabel('Starts on', { exact: true }).blur();
      await button.click();
      const naming = page.getByRole('dialog', { name: 'Track this plan' });
      await naming.getByRole('textbox', { name: 'Name' }).fill('Retirement');
      await naming.getByRole('button', { name: 'Track plan' }).click();
      await expect(track.getByText(/^Saved .*: 120 months from 15\/01\/2010/)).toBeVisible({
        timeout: 60_000,
      });
      await expect(track.getByText(/^Nothing put down yet: the plan lasted in/)).toBeVisible({
        timeout: 60_000,
      });
      await expect(
        track.getByRole('img', { name: /^The balance after each month's withdrawal over/ }),
      ).toBeVisible();
    },
  );

  await demoStep(
    page,
    '1691',
    "Month 12's balance: its percentile on the saved fan and the odds from today",
    async () => {
      await track.getByRole('spinbutton', { name: 'Month' }).fill('12');
      await expect(track.getByText(/^On 15\/01\/2011: the balance after/)).toBeVisible();
      await track.getByRole('spinbutton', { name: 'Balance ₪' }).fill('1000000');
      await track.getByRole('button', { name: 'Save balance' }).click();
      await expect(
        track.getByText(/^On 15\/01\/2011, month 12 of 120, the balance is at percentile \d+/),
      ).toBeVisible({ timeout: 60_000 });
      const balances = track.getByRole('table', { name: 'The balances put down' });
      await expect(balances.getByRole('row').nth(1)).toContainText(
        '1215/01/2011₪1,000,000.00Typed',
      );
      await expect(card('Lasts from today')).toContainText('%');
      await expect(card('Months left')).toContainText('108');
    },
  );

  await demoStep(
    page,
    '1692',
    "Guardrails now: the withdrawal rate against its rails, and the rule's next decision",
    async () => {
      await expect(card('Withdrawal rate now')).toContainText(
        /Above the upper rail|Below the lower rail|Inside the rails/,
      );
      await expect(card('Next decision')).toContainText(/\d{2}\/\d{2}\/\d{4}/);
    },
  );

  await demoStep(
    page,
    '1693',
    'A balance and then the plan deleted: the tab says how to start again',
    async () => {
      await track.getByRole('button', { name: 'Delete month 12' }).click();
      await expect(track.getByText(/^Nothing put down yet/)).toBeVisible({ timeout: 60_000 });
      await track.getByRole('button', { name: 'Delete plan' }).click();
      await page.getByRole('button', { name: 'Delete Retirement' }).click();
      await expect(track.getByRole('button', { name: 'Go to Withdraw' })).toBeVisible();
    },
  );
});

test('the Planner: model risk, one plan on every method (TY11)', async ({ page }) => {
  test.setTimeout(RECORDING ? 900_000 : 180_000);
  await freshStart(page);
  const planner = await plannerOnAapl(page);
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  const runs = withdraw.getByRole('group', { name: 'Model risk runs' });
  const button = withdraw.getByRole('button', { name: 'Model risk' });

  await demoStep(
    page,
    '1698',
    'Model risk runs: the seven methods, all ticked at first',
    async () => {
      await withdraw.getByLabel('Starts on', { exact: true }).fill('15/01/2010');
      await withdraw.getByLabel('Starts on', { exact: true }).blur();
      await withdraw.locator('summary', { hasText: 'History and simulated worlds' }).click();
      await withdraw.getByLabel('Worlds', { exact: true }).fill('100');
      await expect(runs.getByRole('checkbox')).toHaveCount(7);
      for (const box of await runs.getByRole('checkbox').all()) await expect(box).toBeChecked();
      await runs.getByRole('checkbox', { name: 'stationary blocks' }).uncheck();
      await expect(button).toBeEnabled();
    },
  );

  await demoStep(
    page,
    '1699',
    'Model risk: each method’s P(success) side by side, the spread and its sentence',
    async () => {
      await button.click();
      const table = withdraw.getByRole('table', {
        name: 'Model risk: the same plan on every method',
      });
      await expect(table).toBeVisible({ timeout: 120_000 });
      // Six methods ticked, then the spread.
      await expect(table.getByRole('row')).toHaveCount(8);
      await expect(table.getByRole('row').nth(2)).toContainText('cut from history (the plan’s)');
      await expect(table.getByRole('row').last()).toContainText(
        /Spread: the largest less the smallest[\d.]+ points/,
      );
      await expect(
        withdraw.getByText(/^(The answer depends on the assumption|The methods agree)/),
      ).toBeVisible();
    },
  );

  await demoStep(
    page,
    '1700',
    'An edit clears the table; both phases run no model risk and say so',
    async () => {
      await withdraw.getByLabel('Amount ₪ a month, net').fill('5000');
      await expect(withdraw.getByRole('table', { name: /^Model risk/ })).toHaveCount(0);
      await withdraw.getByLabel('The account is', { exact: true }).selectOption('plan');
      await withdraw.getByLabel('Run the deposit years in every realization').check();
      await expect(button).toHaveCount(0);
      await expect(
        withdraw.getByText('Both phases run no model risk: run the withdrawals alone for that.'),
      ).toBeVisible();
    },
  );
});
