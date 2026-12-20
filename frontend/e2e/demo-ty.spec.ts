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
