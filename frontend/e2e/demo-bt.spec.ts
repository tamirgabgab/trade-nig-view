import { expect, test, type Page } from '@playwright/test';

import { agentLog } from './agentLog.ts';
import { deleteStrategy, pastTrendAccount, removeModel, saveEdgeModel } from './agentModel.ts';
import { demoStep, RECORDING, saveDemo } from './demo.ts';
import { expectAccessible, expectUncut, freshStart } from './fixtures.ts';

/**
 * Phase BT's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos BT` records it. BT0 and BT1 (ADR 0259): 2085 to 2091; BT2 (ADR 0261) and
 * BT3 (ADR 0262): 2106 to 2111; BT4 (ADRs 0264 to 0266): 2127 to 2131; BT5
 * (ADR 0269): 2158 to 2161; BT6 (ADR 0271): 2175.
 */

let model: string | null = null;

test.afterEach(async ({ page }, info) => {
  // Another spec saves the profile's v1 too.
  if (model !== null) await deleteStrategy(page.request, model);
  model = null;
  await removeModel(page.request, null); // the trend portfolio's account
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
    '2085',
    'Strategy › Leaderboard: a ready list of diversified ETFs fills the symbols',
    async () => {
      await board.getByLabel('Fill with a ready list').selectOption('Diversified ETFs');
      await expect(symbols).toHaveValue('SPY, XLF, XLK'); // those of the E2E universe
    },
  );

  await demoStep(
    page,
    '2086',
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
    '2087',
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
    '2088',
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
    '2089',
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
    '2090',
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
    '2091',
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

test('one account of many assets, its robustness, and its life on paper', async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 300_000);
  await freshStart(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  const tab = await strategyTab(page);
  await tab
    .getByRole('navigation', { name: 'Strategy sections' })
    .getByRole('button', { name: 'Leaderboard' })
    .click();
  const board = tab.getByRole('region', { name: 'Leaderboard', exact: true });
  const rows = board.getByRole('table', { name: 'Portfolio rows' });

  await demoStep(
    page,
    '2106',
    'Leaderboard › Portfolio: one account of many assets, with the trend times and how often it may trade',
    async () => {
      await board.getByRole('radio', { name: 'Portfolio' }).click();
      await expect(board.getByRole('textbox', { name: 'Symbols' })).toHaveValue(/^SPY, /);
      await expect(board.getByLabel('What the models are for')).toHaveValue('risk');
      await expect(board).toContainText('1 week, 2 weeks, 1 month, 2 months, 3 months');
      await expect(board.getByRole('checkbox', { name: 'Every day' })).not.toBeChecked();
      await expect(board.getByRole('checkbox', { name: 'Every two weeks' })).toBeChecked();
    },
  );

  // The e2e data's funds and JPM share their days, from 2021: shorter windows fit them.
  await board.getByRole('textbox', { name: 'Symbols' }).fill('SPY, XLK, XLF, JPM');
  await board.getByLabel('In sample, years').fill('1');
  await board.getByLabel('Out of sample, years').fill('0.5');
  await board.getByLabel('Out of sample, years').blur();

  await demoStep(
    page,
    '2175',
    'A value the form refuses holds Run, and shows which one it is',
    async () => {
      const slippage = board.getByLabel('Slippage, bps');
      const typed = await slippage.inputValue();
      await slippage.fill('-5');
      await slippage.blur(); // its message moves Run down a line
      await board.getByRole('button', { name: 'Run', exact: true }).click();
      await expect(slippage).toBeFocused();
      await expect(rows).toHaveCount(0);
      await expect(board.getByRole('button', { name: 'Run', exact: true })).toBeEnabled();
      await slippage.fill(typed);
      await slippage.blur();
    },
  );

  await demoStep(
    page,
    '2107',
    'Three ways side by side: fixed times, times searched again in every window, and all of them at once',
    async () => {
      const started = page.waitForResponse((r) => r.url().endsWith('/trend-portfolio/run'));
      await board.getByRole('button', { name: 'Run', exact: true }).click();
      await started;
      await expect(board).toContainText('is seen only by the chosen model', { timeout: 120_000 });
      for (const way of ['Fixed', 'Search', 'Average']) {
        await expect(rows.getByRole('button', { name: new RegExp(`^${way}: `) })).toBeVisible();
      }
      await rows.scrollIntoViewIfNeeded();
      await page.screenshot({ path: 'test-results/bt-portfolio.png' });
    },
  );

  await demoStep(
    page,
    '2108',
    'The open row: its account against holding, 60/40 for information, and its shares at the newest close',
    async () => {
      const account = board.getByRole('table', { name: /^Account of / });
      await expect(account.getByRole('row', { name: 'Deepest fall' })).toContainText(/\d%/);
      await board.getByText('Its shares at the close of').click();
      const shares = board.getByRole('table', { name: /^Shares of / });
      await expect(shares.getByRole('row', { name: /^Cash/ })).toContainText('%');
      await shares.scrollIntoViewIfNeeded();
    },
  );

  await demoStep(
    page,
    '2109',
    'Check robustness: six tests of the account, one thing changed at a time',
    async () => {
      const check = board.getByRole('button', { name: 'Check robustness' });
      await check.click();
      const robust = board.getByRole('table', { name: /^Robustness of / });
      await expect(robust).toBeVisible({ timeout: 120_000 });
      await expect(robust.getByRole('row')).toHaveCount(7);
      await expect(robust.getByRole('row', { name: /^Against shuffled prices/ })).toContainText(
        'of 50 copies',
      );
      await robust.scrollIntoViewIfNeeded();
      await expect(rows).toContainText(/\d of 6/);
      await page.screenshot({ path: 'test-results/bt-robustness.png' });
    },
  );
  await expectAccessible(page, 'the Portfolio board');
  await expectUncut(page, board);
  await page.setViewportSize({ width: 1440, height: 900 });

  await demoStep(
    page,
    '2110',
    'Settings › Calculations: how much of its Sharpe a row must keep to pass a test, half at first',
    async () => {
      await page.getByRole('button', { name: 'Settings', exact: true }).click();
      const dialog = page.getByRole('dialog', { name: 'Settings' });
      await dialog.getByRole('tab', { name: 'Calculations' }).click();
      const keep = dialog.getByLabel('Robustness check: Sharpe left (%)');
      await expect(keep).toHaveValue('50');
      await keep.scrollIntoViewIfNeeded();
      await page.keyboard.press('Escape');
    },
  );

  const agents = page.getByRole('region', { name: 'Agents' });
  const account = agents.getByRole('region', { name: 'My trend' });
  await demoStep(
    page,
    '2127',
    'Open a paper account on a row: its name, the amount and the stop rule; what the row lacks is ticked first',
    async () => {
      await board.getByRole('button', { name: 'Open a paper account' }).click();
      const dialog = page.getByRole('dialog', { name: /^Open a paper account: / });
      await dialog.getByLabel('Name').fill('My trend');
      await expect(dialog.getByLabel(/^Pause it when its record falls below/)).toBeChecked();
      const seen = dialog.getByLabel('I have seen this');
      if ((await seen.count()) > 0) await seen.check();
      await expectAccessible(page, 'Open a paper account');
      await page.screenshot({ path: 'test-results/bt-open-account.png' });
      await dialog.getByRole('button', { name: 'Open the account' }).click();
      await expect(account).toContainText('Flat until its first session', { timeout: 60_000 });
      await expect(account).toContainText(/Checked from 60 sessions on; it has 0\./);
      await expect(account.getByRole('tab')).toHaveText(['Assets', 'Journal', 'Track record']);
      await page.screenshot({ path: 'test-results/bt-trend-account.png' });
    },
  );

  const bots = agents.getByRole('table', { name: 'Bots by stage' });
  await demoStep(
    page,
    '2128',
    'Agents › Home: every bot by its stage, from an idea to a paper account, with what it lacks to move on',
    async () => {
      await agents.getByRole('tab', { name: 'Home' }).click();
      await expect(bots.getByRole('row', { name: /^My trend/ })).toContainText(
        '60 more sessions before its record can be judged',
      );
      await expectAccessible(page, 'Home');
      await expectUncut(page, agents);
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.screenshot({ path: 'test-results/bt-stages.png' });
    },
  );

  await demoStep(
    page,
    '2129',
    'An account is retired only with a reason, and its rule goes into the failure log',
    async () => {
      await bots.getByRole('button', { name: 'My trend' }).click();
      await account.getByRole('button', { name: 'Retire' }).click();
      const dialog = page.getByRole('dialog', { name: 'Retire the account' });
      const retire = dialog.getByRole('button', { name: 'Retire the account' });
      await expect(retire).toBeDisabled();
      await dialog.getByLabel(/^Why, in your words/).fill('It trades more than I want');
      await retire.click();
      await expect(dialog).toBeHidden();
      await agents.getByRole('tab', { name: 'Home' }).click();
      await agents.getByText(/^Failure log: \d+ rules? fell, the last on /).click();
      const log = agents.getByRole('table', { name: 'Failure log' });
      await expect(
        log.getByRole('row').filter({ hasText: 'It trades more than I want' }),
      ).toContainText('Paper account');
      await log.scrollIntoViewIfNeeded();
      await page.screenshot({ path: 'test-results/bt-failures.png' });
    },
  );

  await demoStep(
    page,
    '2130',
    'Back on its board, the row says that this rule fell before',
    async () => {
      await page.getByRole('button', { name: 'Chart', exact: true }).click();
      await expect(rows).toContainText('Fell before: paper account');
      await rows.scrollIntoViewIfNeeded();
    },
  );
});

test("the research agent's proposal as a strategy", async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 120_000);
  await freshStart(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  // No condition survives on the E2E data: the agent's log is served.
  const log = agentLog();
  await page.route('**/api/research/agent/log', (route) => route.fulfill({ json: log }));
  await page.route('**/api/research/agent/proposals/p1/test', (route) => {
    Object.assign(log.proposals[0] ?? {}, { tested: 'research_p1' });
    return route.fulfill({ json: log.proposals[0] });
  });

  await demoStep(
    page,
    '2131',
    'Agents › Research agent: Test as a strategy puts a proposal on the Position leaderboard, beside Approve and Dismiss',
    async () => {
      await page.getByRole('button', { name: 'Agents', exact: true }).click();
      const agents = page.getByRole('region', { name: 'Agents', exact: true });
      await agents.getByRole('tab', { name: 'Research agent' }).click();
      const card = agents.getByRole('article', { name: 'Proposal: RSI(14) below 30' });
      await expect(card.getByRole('button', { name: 'Approve' })).toBeVisible();
      await expect(card.getByRole('button', { name: 'Dismiss' })).toBeVisible();
      await card.getByRole('button', { name: 'Test as a strategy' }).click();
      const go = card.getByRole('button', { name: 'Open the Position leaderboard' });
      await expect(go).toBeVisible();
      await go.scrollIntoViewIfNeeded();
      await expectAccessible(page, 'a proposal');
      await page.screenshot({ path: 'test-results/bt-proposal.png' });
      await go.click();
      const board = page.getByRole('region', { name: 'Leaderboard', exact: true });
      await expect(board.getByRole('radio', { name: 'Position' })).toBeChecked();
    },
  );
});

test("Agents' Home, and how far a recommendation is proven", async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 300_000);
  await pastTrendAccount(page.request); // first: it deletes the model's symbols
  model = await saveEdgeModel(page.request);
  // No condition survives on the E2E data: the agent's log is served, and so is what it asks for.
  await page.route('**/api/research/agent/log', (route) => route.fulfill({ json: agentLog() }));
  await page.route('**/api/lifecycle', async (route) => {
    const life = (await (await route.fetch()).json()) as { bots: object[] };
    const proposal = { kind: 'proposal', stage: 'idea', id: 'p1', name: 'RSI(14) below 30' };
    const none = { board: null, side: 'long', role: null, since: null, why: null, left: null };
    life.bots.push({ ...none, ...proposal, needs: ['Approve it'], waiting: true });
    await route.fulfill({ json: life });
  });
  await freshStart(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  const agents = page.getByRole('region', { name: 'Agents', exact: true });

  await demoStep(
    page,
    '2158',
    'Agents opens on Home: what waits for you first, then each paper account in a row, then every rule by its stage',
    async () => {
      await page.getByRole('button', { name: 'Agents', exact: true }).click();
      await expect(agents.getByRole('tab', { name: 'Home' })).toHaveAttribute(
        'aria-selected',
        'true',
      );
      await expect(agents.getByRole('list', { name: 'Waiting for you' })).toContainText(
        'RSI(14) below 30 of the research agent',
      );
      const row = agents
        .getByRole('table', { name: 'Paper accounts' })
        .getByRole('row', { name: /^Trend portfolio, Fixed/ });
      await expect(row).toContainText(/₪[\d,.]+/);
      await expect(row).toContainText('Not judged yet');
      await expect(row.locator('polyline')).toBeVisible();
      await expectAccessible(page, 'Home');
      await expectUncut(page, agents);
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.screenshot({ path: 'test-results/bt-home.png' });
    },
  );

  await demoStep(
    page,
    '2159',
    'The research agent is a tab of Agents now, and its old address in Sectors leads there',
    async () => {
      await agents.getByRole('button', { name: 'RSI(14) below 30' }).first().click();
      const card = agents.getByRole('article', { name: 'Proposal: RSI(14) below 30' });
      await expect(card).toBeVisible();
      await page.evaluate(() => {
        location.hash = '#/sectors/agent';
      });
      await expect(card).toBeVisible();
      await expect(page).toHaveURL(/#\/agents\/research-agent$/);
    },
  );

  await demoStep(
    page,
    '2160',
    'A recommendation: beside the expected value, how far its model is proven (Deflated Sharpe, record, holdout)',
    async () => {
      await agents.getByRole('tab', { name: 'Recommendations' }).click();
      await agents
        .getByRole('radiogroup', { name: 'Profile' })
        .getByRole('radio', { name: 'Long-term' })
        .click();
      const ticket = agents.getByRole('article');
      await expect(ticket).toBeVisible({ timeout: 60_000 });
      const top = ticket.getByLabel('Key numbers');
      for (const name of [
        'Expected value after costs',
        'Deflated Sharpe',
        'Track record',
        'Holdout, a year',
      ])
        await expect(top.getByText(name)).toBeVisible();
      await page.screenshot({ path: 'test-results/bt-ticket.png' });
    },
  );

  await demoStep(
    page,
    '2161',
    'Ranking: one line says what is missing, in place of tables full of "Not tested"',
    async () => {
      await agents.getByRole('tab', { name: 'Ranking' }).click();
      const recompute = agents.getByRole('button', { name: 'Recompute', exact: true });
      await recompute.click();
      await expect(recompute).toBeEnabled({ timeout: 180_000 });
      await expect(agents.getByText(/^Not tested: a day needs 30 stocks/)).toHaveCount(2);
      await page.screenshot({ path: 'test-results/bt-ranking.png' });
    },
  );
});
