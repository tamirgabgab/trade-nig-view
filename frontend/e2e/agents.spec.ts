import { expect, test, type APIRequestContext } from '@playwright/test';

import { expectAccessible, freshStart } from './fixtures.ts';

// The Agents view (AG1b, ADR 0089): a profile's board of order tickets from its saved model, and
// the paper agents. The model is saved here from a long-term leaderboard run on three synthetic
// symbols whose drift persists for years (the backend's planted edge: the trend families find
// it), and deleted at the end with them: the Strategy spec saves its own "Long-term — v1".

test.use({ viewport: { width: 1440, height: 900 } });

const BOARD = '/api/leaderboard/long_term';
const SYMBOLS = [1, 2, 3].map((k) => `SYN:E2EREV${String(k)}`);

/** A reversal scenario of 10,000 days from 1980 (to 2007): six windows of 10 years and 3. */
async function synthetic(request: APIRequestContext, symbol: string, seed: number) {
  const definition = {
    kind: 'scenario',
    name: symbol.slice(4).toLowerCase(),
    full_name: `reversal ${String(seed)}`,
    scenario: 'reversal',
    seed,
    first_date: '1980-01-01',
    first_price: 100,
    bars: 10_000,
    currency: 'USD',
  };
  const put = await request.put(`/api/synthetic/${symbol}`, { data: { revision: 0, definition } });
  expect(put.ok(), await put.text()).toBe(true);
}

interface Run {
  status: string;
  error: string | null;
  rows: { family: string; side: string }[];
}

/** A long-term model, saved as the leaderboard saves its top row; resolves to its name. */
async function saveModel(request: APIRequestContext): Promise<string> {
  for (const [k, symbol] of SYMBOLS.entries()) await synthetic(request, symbol, k + 1);
  const board = (await (await request.get(BOARD)).json()) as { defaults: Record<string, unknown> };
  const config = { ...board.defaults, symbols: SYMBOLS };
  expect((await request.post(`${BOARD}/run`, { data: config })).ok()).toBe(true);
  let run: Run | undefined;
  await expect
    .poll(
      async () => {
        run = ((await (await request.get(BOARD)).json()) as { run: Run }).run;
        return run.status;
      },
      { timeout: 150_000, intervals: [1000] },
    )
    .not.toBe('running');
  const top = run?.rows[0];
  if (run?.status !== 'done' || top === undefined) throw new Error(`run: ${String(run?.error)}`);
  const saved = await request.post(`${BOARD}/save`, { data: top });
  expect(saved.ok()).toBe(true);
  return ((await saved.json()) as { name: string }).name;
}

test('AG1b: a board of order tickets, and a paper agent made, run and deleted', async ({
  page,
}) => {
  test.setTimeout(300_000);
  await freshStart(page);
  const name = await saveModel(page.request);
  const edge = !name.endsWith('(does not beat buy-and-hold)');

  await page.getByRole('button', { name: 'Agents', exact: true }).click();
  const view = page.getByRole('region', { name: 'Agents' });
  await view
    .getByRole('group', { name: 'Profile' })
    .getByRole('button', { name: 'Long-term' })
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
  } else {
    await expect(view.getByRole('heading', { name: 'No edge found: hold the index' })).toBeVisible({
      timeout: 60_000,
    });
  }
  await page.screenshot({ path: 'test-results/agents-recommendations.png' });
  await expectAccessible(page, 'Recommendations');

  // A past day: within the model's data, so marked in-sample when it has a ticket.
  await view.getByLabel('As of', { exact: true }).fill('30/06/2005');
  await view.getByLabel('As of', { exact: true }).press('Enter');
  await expect(view).toContainText('as of 2005-06-30', { timeout: 60_000 });
  if (edge && (await view.getByRole('article').count()) > 0) {
    await expect(view.getByRole('article')).toContainText('In-sample');
  }
  await view.getByRole('button', { name: 'Last closed bar' }).click();
  await expect(view).toContainText('the last closed bar');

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
  const detail = view.getByRole('region', { name: 'E2E replay' });
  await expect(detail).toContainText('Not started yet');
  await detail.getByRole('button', { name: 'Run to the last closed bar' }).click();
  await expect(detail.getByText('Since start')).toBeVisible({ timeout: 60_000 });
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

  // The model and its symbols leave with the test: the Strategy spec saves its own "v1".
  const saved = await page.request.get(`/api/strategies/${encodeURIComponent(name)}`);
  const revision = ((await saved.json()) as { revision: number }).revision;
  await page.request.delete(
    `/api/strategies/${encodeURIComponent(name)}?revision=${String(revision)}`,
  );
  for (const symbol of SYMBOLS) await page.request.delete(`/api/synthetic/${symbol}?revision=1`);
});
