import { expect, test } from '@playwright/test';

import { NO_EDGE, removeModel, saveModel, SYMBOLS } from './agentModel.ts';
import { expectAccessible, freshStart } from './fixtures.ts';

// The Agents view (AG1b, ADR 0089; AG2, ADR 0090): a profile's board of order tickets from its
// saved model, its live account in shekels, and the paper agents. The model is saved here from a
// long-term leaderboard run on three synthetic symbols (agentModel.ts), and deleted at the end
// with them: the Strategy spec saves its own "Long-term — v1".

test.use({ viewport: { width: 1440, height: 900 } });

let name: string | null = null;
// The model, its symbols and every agent leave with the test, also when it fails (the guide's walk
// and pictures make the same symbols): the Strategy spec saves its own "v1".
test.afterEach(async ({ request }) => {
  await removeModel(request, name);
  name = null; // removed: the next test has none of its own
});

test('AG1b-AG4: a board of order tickets, a paper agent, a live account and a portfolio', async ({
  page,
}) => {
  test.setTimeout(300_000);
  await freshStart(page);
  name = await saveModel(page.request);
  const edge = !name.endsWith(NO_EDGE);

  await page.getByRole('button', { name: 'Agents', exact: true }).click();
  const view = page.getByRole('region', { name: 'Agents' });
  await view.getByRole('tab', { name: 'Recommendations' }).click();
  await view
    .getByRole('radiogroup', { name: 'Profile' })
    .getByRole('radio', { name: 'Long-term' })
    .click();
  await expect(view.getByLabel('Model')).toHaveValue(name, { timeout: 60_000 });
  await expect(view).toContainText('A model’s output, not financial advice');
  if (edge) {
    // Its tickets, the first shown in full: an order in one sentence and its sections.
    const list = view.getByRole('list', { name: 'Recommendations' });
    await expect(list.getByRole('listitem').first()).toBeVisible({ timeout: 60_000 });
    const ticket = view.getByRole('article');
    for (const section of ['Order', 'Exits', 'Context', 'Size', 'Forecast', 'Evidence']) {
      await expect(ticket.getByRole('heading', { name: section })).toBeVisible();
    }
    await expect(ticket).toContainText('Forward record');
    // Its Why (AG7): Claude is off on the E2E data, and the ticket says how to turn it on.
    await expect(ticket.getByRole('heading', { name: 'Why' })).toBeVisible();
    await expect(ticket).toContainText('Claude is off, so it cannot explain a recommendation');
    // The meta-label filter (AG6): its card under the board, then its line on the ticket.
    const filter = view.getByRole('region', { name: 'Meta-label filter' });
    await expect(filter.getByText(/^The newest /)).toBeVisible({ timeout: 120_000 });
    await expect(filter).toContainText(/\d+ taken, \d+ passed on/);
    await expect(filter).toContainText(/An edge|No edge found|Not enough yet/);
    await expect(ticket.getByText('Meta-label filter')).toBeVisible();
    await expect(ticket).toContainText(/(?:Take|Pass on) \(P\(earn\)|No filter: /, {
      timeout: 60_000,
    });
  } else {
    const none = view.getByRole('region', { name: 'No edge found: hold the index' });
    await expect(none).toContainText(
      /Rule: .+ It failed (?:in both|out of sample|on the holdout)\./,
      {
        timeout: 60_000,
      },
    );
  }
  await page.screenshot({ path: 'test-results/agents-recommendations.png' });
  await expectAccessible(page, 'Recommendations');

  // A past day: within the model's data, so marked in-sample when it has a ticket.
  await view.getByLabel('As of', { exact: true }).fill('30/06/2005');
  await view.getByLabel('As of', { exact: true }).press('Enter');
  await expect(view).toContainText('as of 30/06/2005', { timeout: 60_000 });
  if (edge && (await view.getByRole('article').count()) > 0) {
    await expect(view.getByRole('article')).toContainText('In-sample');
    // A past day's ticket has no filter line: the filter's model learnt from later trades.
    await expect(view.getByRole('article')).not.toContainText('Meta-label filter');
  }
  await view.getByRole('button', { name: 'Last closed bar' }).click();
  await expect(view).toContainText('the last closed bar');

  // The Reviews tab (AG7): without Claude, no review yet and a note in place of Review now.
  await view.getByRole('tab', { name: 'Reviews' }).click();
  await expect(view).toContainText('No review of the Long-term profile yet');
  await expect(view).toContainText('Claude is off, so it cannot review');
  await expect(view.getByRole('button', { name: 'Review now' })).toHaveCount(0);
  await expectAccessible(page, 'Reviews');

  // A paper agent on that model: a replay of 2005 and 2006, run, then deleted (named in the confirmation).
  await view.getByRole('tab', { name: 'Paper agents' }).click();
  await view.getByRole('button', { name: 'New paper agent' }).click();
  const panel = view.getByRole('complementary', { name: 'New paper agent' });
  await panel.getByLabel('Name').fill('E2E replay');
  await panel.getByLabel('Model').selectOption(name);
  await expect(panel).toContainText(`Its symbols (3): ${SYMBOLS.join(', ')}`);
  await panel.getByLabel('Start', { exact: true }).fill('03/01/2005');
  await panel.getByLabel('Start', { exact: true }).press('Enter');
  await panel.getByLabel('End', { exact: true }).fill('29/12/2006');
  await panel.getByLabel('End', { exact: true }).press('Enter');
  await expectAccessible(page, 'New paper agent');
  await panel.getByRole('button', { name: 'Create the agent' }).click();
  await expect(panel).toHaveCount(0);
  // The focus back on the list's button, also after the first agent (UT1: the empty page's is gone).
  await expect(view.getByRole('button', { name: 'New paper agent' })).toBeFocused();
  const detail = view.getByRole('region', { name: 'E2E replay' });
  await expect(detail).toContainText('Not started yet');
  await detail.getByRole('button', { name: 'Run to the last closed bar' }).click();
  await expect(detail.getByText('Since start')).toBeVisible({ timeout: 60_000 });
  // 2005 and 2006 are within the model's data (to 2007): its results are no forward evidence.
  await expect(detail.getByText('In-sample', { exact: true })).toHaveAttribute(
    'title',
    /^Bars up to .*: those results are not forward evidence$/,
  );
  await expect(detail).toContainText('Paper only: no order leaves ChartLab');
  await detail.getByRole('tab', { name: 'Journal' }).click();
  await expect(detail.getByRole('table')).toContainText('start');
  await page.screenshot({ path: 'test-results/agents-paper.png' });
  await expectAccessible(page, 'Paper agents');

  await detail.getByRole('button', { name: 'Delete' }).click();
  const confirm = page.getByRole('alertdialog');
  await expect(confirm).toContainText('E2E replay');
  await confirm.getByRole('button', { name: 'Delete E2E replay' }).click();
  await expect(view.getByRole('region', { name: 'E2E replay' })).toHaveCount(0);

  // AG2: the model's live account in shekels, started flat, paused, resumed and retired.
  await view.getByRole('tab', { name: 'Accounts' }).click();
  const accounts = view.getByRole('tabpanel', { name: 'Accounts' });
  await accounts.getByRole('button', { name: /^Long-term/ }).click();
  await expect(accounts).toContainText('No Long-term account yet');
  await accounts.getByRole('button', { name: 'Start an account' }).click();
  const start = view.getByRole('complementary', { name: 'Start the Long-term account' });
  await expectAccessible(page, 'Start an account');
  if (!edge) {
    // A model that does not beat buy-and-hold cannot run an account: hold the index.
    await start.getByRole('button', { name: 'Start the account' }).click();
    await expect(start.getByRole('alert')).toContainText('beats buy-and-hold');
    await start.getByRole('button', { name: 'Cancel' }).click();
  } else {
    await expect(start.getByLabel('Model')).toHaveValue(name);
    // BT3: its robustness was not checked: told, and ticked before a start.
    await expect(start.getByRole('button', { name: 'Start the account' })).toBeDisabled();
    await start.getByLabel('I have seen this').check();
    await start.getByRole('button', { name: 'Start the account' }).click();
    await expect(start).toHaveCount(0);
    const account = view.getByRole('region', { name: 'Long-term account' });
    await expect(account).toContainText('Flat until its first session');
    await expect(account).toContainText('₪100,000');
    await accounts.getByRole('button', { name: 'Update now' }).click();
    await expect(accounts.getByRole('status')).toContainText(/Ran|Nothing new/, {
      timeout: 60_000,
    });
    await account.getByRole('button', { name: 'Pause' }).click();
    await expect(account).toContainText('Paused');
    await account.getByRole('button', { name: 'Resume' }).click();
    await expect(account.getByRole('button', { name: 'Pause' })).toBeVisible();
    await account.getByRole('tab', { name: 'Journal' }).click();
    await expect(account.getByRole('table')).toContainText('resume');
    // AG3: nothing reconciled until a session's bars are final; Reconcile now says why not yet.
    await account.getByRole('tab', { name: 'Reconciliation' }).click();
    await expect(account).toContainText('Not reconciled yet');
    await account.getByRole('button', { name: 'Reconcile now' }).click();
    await expect(account.getByRole('alert').or(account.getByText(/\d+ the same, /))).toBeVisible({
      timeout: 60_000,
    });
    // AG5: its evaluation against its models' band, each figure with what it needs.
    await account.getByRole('tab', { name: /^Track record/ }).click();
    await expect(
      account
        .getByLabel('Compare with')
        .or(account.getByText('Its track record starts with its first run.')),
    ).toBeVisible({ timeout: 60_000 });
    if ((await account.getByLabel('Compare with').count()) > 0) {
      await expect(account).toContainText('Not enough yet');
    }
    await page.screenshot({ path: 'test-results/agents-accounts.png' });
    await expectAccessible(page, 'Accounts');
    await account.getByRole('button', { name: 'Retire' }).click();
    const retire = page.getByRole('dialog');
    await expect(retire).toContainText('Long-term account');
    await retire.getByLabel(/^Why, in your words/).fill('The test is over');
    await retire.getByRole('button', { name: 'Retire the account' }).click();
    await expect(accounts).toContainText('No Long-term account yet');
    await expect(accounts.getByRole('navigation', { name: 'Earlier accounts' })).toContainText(
      name,
    );

    // AG4: a portfolio of the model, named, beside the profile's accounts, its limits the
    // profile's (its Risk card comes with its first run, after the next session); retired.
    await accounts.getByRole('button', { name: /^Portfolio / }).click();
    await accounts.getByRole('button', { name: 'Start a portfolio' }).click();
    const panel = view.getByRole('complementary', { name: 'Start a portfolio' });
    await panel.getByLabel('Name').fill('E2E portfolio');
    await panel.getByLabel(name).check();
    await expect(panel.getByLabel('Kill switch %')).toHaveValue('25'); // the Long-term profile's
    await expectAccessible(page, 'Start a portfolio');
    await panel.getByLabel('I have seen this').check();
    await panel.getByRole('button', { name: 'Start the portfolio' }).click();
    await expect(panel).toHaveCount(0);
    const portfolio = view.getByRole('region', { name: 'E2E portfolio' });
    await expect(portfolio).toContainText('equal weights');
    await expect(accounts.getByRole('button', { name: /^Portfolio / })).toContainText('1 running');
    await portfolio.getByRole('button', { name: 'Retire' }).click();
    const over = page.getByRole('dialog');
    await over.getByLabel(/^Why, in your words/).fill('The test is over');
    await over.getByRole('button', { name: 'Retire the account' }).click();
    await expect(accounts).toContainText('No portfolio yet');
  }
});

test('QB8: the ranking runs as a job and says why its board is empty', async ({ page }) => {
  test.setTimeout(240_000);
  await freshStart(page);
  await page.getByRole('button', { name: 'Agents', exact: true }).click();
  const view = page.getByRole('region', { name: 'Agents' });
  await view.getByRole('tab', { name: 'Ranking' }).click();
  await expect(view.getByText(/Shown only:/)).toBeVisible();
  const recompute = view.getByRole('button', { name: 'Recompute', exact: true });
  await recompute.click();
  await expect(recompute).toBeEnabled({ timeout: 180_000 }); // the run (and its Cancel) ended
  await expect(view.getByText(/^Computed (just now|\d+ min ago)/)).toBeVisible();
  // Four stocks: under the 30 a day the IC needs, nothing is tested and the board stays empty. A
  // line says so for the composite and one for the features, in place of their tables (BT5).
  await expect(
    view.getByText(/^Not tested: a day needs 30 stocks, and \d+ have bars\.$/),
  ).toHaveCount(2);
  await expect(view.getByRole('table', { name: /tests$/ })).toHaveCount(0);
  await expect(view.getByText(/The composite did not pass the test/)).toBeVisible();
  await expect(view.getByRole('table', { name: 'Ranking board' })).toHaveCount(0);
  await expectAccessible(page, 'Ranking');
});
