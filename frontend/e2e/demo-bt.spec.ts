import { expect, test, type Page } from '@playwright/test';

import { deleteStrategy } from './agentModel.ts';
import { demoStep, RECORDING, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase BT's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos BT` records it. BT0 and BT1 (ADR 0258): 2073 to 2079.
 */

let model: string | null = null;

test.afterEach(async ({ page }, info) => {
  // Another spec saves the profile's v1 too.
  if (model !== null) await deleteStrategy(page.request, model);
  model = null;
  await saveDemo({ page }, info);
});

async function strategyTab(page: Page) {
  await page.getByRole('button', { name: 'Show strategy' }).click();
  return page.getByRole('region', { name: 'Strategy' });
}

test('a leaderboard of models that cut risk', async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 240_000);
  await freshStart(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  const tab = await strategyTab(page);
  await tab
    .getByRole('navigation', { name: 'Strategy sections' })
    .getByRole('button', { name: 'Leaderboard' })
    .click();
  const board = tab.getByRole('region', { name: 'Leaderboard', exact: true });
  await board.getByRole('radio', { name: 'Long-term' }).click();
  const symbols = board.getByRole('textbox', { name: 'Symbols' });

  await demoStep(
    page,
    '2073',
    'Strategy › Leaderboard: a ready list of diversified ETFs fills the symbols',
    async () => {
      await board.getByLabel('Fill with a ready list').selectOption('Diversified ETFs');
      await expect(symbols).toHaveValue('SPY, XLF, XLK'); // those of the E2E universe
    },
  );

  await demoStep(
    page,
    '2074',
    'What the models are for is chosen before the run: to beat holding, or to cut risk',
    async () => {
      const role = board.getByLabel('What the models are for');
      await expect(role).toHaveValue('beat');
      await role.selectOption('risk');
      await expect(board).toContainText('falls at most 50% as far (Settings › Calculations)');
      await expect(board).toContainText('Chosen before the run: every row is judged by it.');
    },
  );

  // The e2e data has one long history (AAPL): shorter windows give it enough trades.
  await symbols.fill('NVDA, AAPL');
  await board.getByLabel('In sample, years').fill('5');
  await board.getByLabel('Out of sample, years').fill('2');
  await board.getByLabel('Out of sample, years').blur();

  await demoStep(
    page,
    '2075',
    'Every row is judged by that role on one account of all its symbols: the Passes column',
    async () => {
      // An earlier spec's run may stand on the board: this one's start, then its role's answer.
      const started = page.waitForResponse((r) => r.url().endsWith('/long_term/run'));
      await board.getByRole('button', { name: 'Run', exact: true }).click();
      await started;
      await expect(board).toContainText('Cuts risk, on one account', { timeout: 180_000 });
      const rows = board.getByRole('table', { name: 'Leaderboard rows' });
      await expect(rows.getByRole('columnheader', { name: 'Passes' })).toBeVisible();
      await expect(rows.getByRole('cell', { name: /^(Yes|No)$/ })).not.toHaveCount(0);
      await rows.scrollIntoViewIfNeeded();
    },
  );

  await demoStep(
    page,
    '2076',
    'The account beside holding: the return, after tax for information, the Sharpe and the deepest fall',
    async () => {
      const account = board.getByRole('table', { name: /^Account of / });
      await account.scrollIntoViewIfNeeded();
      for (const name of ['Return a year', 'After tax', 'Sharpe', 'Deepest fall']) {
        await expect(account.getByRole('row', { name })).toContainText(/\d/);
      }
      await expect(board).toContainText(
        'Cuts risk, on one account of all its symbols? Out of sample: ',
      );
      await expect(board).toContainText('After tax is an estimate for information');
      await page.screenshot({ path: 'test-results/bt-account.png' });
    },
  );

  await demoStep(
    page,
    '2077',
    'A saved model carries its role in its name, whether it cuts risk or not',
    async () => {
      await board.getByRole('button', { name: /^Save as v/ }).click();
      const saved = board.getByText(/^Saved as “/);
      await expect(saved).toBeVisible({ timeout: 60_000 });
      model = /“(.+)”/.exec(await saved.innerText())?.[1] ?? null;
      expect(model).toMatch(/^Long-term — v1 .*( · cuts risk|\(does not cut risk\))$/);
    },
  );
});

test('interest on idle cash', async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 120_000);
  await freshStart(page);
  await page.setViewportSize({ width: 1440, height: 900 });

  await demoStep(
    page,
    '2078',
    'Settings › Calculations: the rate idle cash earns, 2% at first, and the fall a model that cuts risk may have',
    async () => {
      await page.getByRole('button', { name: 'Settings', exact: true }).click();
      const dialog = page.getByRole('dialog', { name: 'Settings' });
      await dialog.getByRole('tab', { name: 'Calculations' }).click();
      await expect(dialog.getByLabel('Risk-free rate, a year (%)')).toHaveValue('2');
      await expect(dialog.getByLabel('Idle cash earns this rate')).toBeChecked();
      const fall = dialog.getByLabel("Cuts risk: fall against holding's (%)");
      await expect(fall).toHaveValue('50');
      await fall.scrollIntoViewIfNeeded();
      await page.keyboard.press('Escape');
    },
  );

  await demoStep(
    page,
    '2079',
    'A backtest earns it while it is out of the market, and its Sharpe reads the return above it',
    async () => {
      const tab = await strategyTab(page);
      await tab
        .getByRole('combobox', { name: 'Strategy' })
        .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
      await tab.getByRole('button', { name: 'Run backtest' }).click();
      const panel = page.getByRole('region', { name: 'Results panel' });
      await panel.getByRole('tab', { name: 'Performance' }).click({ timeout: 30_000 });
      await expect(panel).toContainText('Idle cash earns 2.00% a year', { timeout: 30_000 });
      await page.screenshot({ path: 'test-results/bt-interest.png' });
    },
  );
});
