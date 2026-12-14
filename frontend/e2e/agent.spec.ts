import { expect, test, type APIRequestContext } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// NT7 (ADR 0170): the research agent on the e2e data, a run to its end and a run stopped. The e2e
// backend is shared: a run stays in the log and in the trial registry on purpose (every candidate
// stays counted), so the spec creates no watcher and deletes any it made in `finally`.
interface Log {
  runs: { id: string; finished: string | null; error: string | null; studied: number }[];
  proposals: { id: string; watcher: string | null; run: string }[];
}

const log = async (request: APIRequestContext) =>
  (await (await request.get('/api/research/agent/log')).json()) as Log;

test('NT7: the agent runs on two symbols, shows its run, and a second run stops', async ({
  page,
}) => {
  test.setTimeout(240_000);
  await freshStart(page);
  const before = new Set((await log(page.request)).runs.map((r) => r.id));
  try {
    await page.getByRole('button', { name: 'Sectors', exact: true }).click();
    const research = page.getByRole('region', { name: 'Sectors', exact: true });
    await research.getByRole('tab', { name: 'Agent' }).click();
    await research.getByRole('combobox', { name: 'Set' }).selectOption('Symbols');
    await research.getByRole('textbox', { name: 'Symbols' }).fill('AAPL, MSFT');
    const candidates = research.getByRole('spinbutton', { name: 'Candidates' });
    await candidates.fill('100');
    await candidates.press('Enter');
    const run = research.getByRole('button', { name: 'Run the agent' });
    await run.click();

    const facts = research.getByLabel('The run');
    await expect(facts).toContainText('2 studied of 2', { timeout: 120_000 });
    await expect(facts).toContainText('100 in this run');
    await expect(run).toBeEnabled();
    const first = (await log(page.request)).runs[0];
    expect(before.has(first?.id ?? '')).toBe(false);
    expect(first).toMatchObject({ studied: 2, error: null });
    expect(first?.finished).not.toBeNull();

    // A long run on the trading universe, stopped from its progress: the log says so.
    await research.getByRole('combobox', { name: 'Set' }).selectOption('The trading universe');
    await candidates.fill('10000');
    await candidates.press('Enter');
    await run.click();
    await research.getByRole('button', { name: 'Cancel' }).click();
    await expect(run).toBeEnabled({ timeout: 30_000 });
    await expect
      .poll(async () => (await log(page.request)).runs[0]?.error, { timeout: 60_000 })
      .toBe('Stopped');
  } finally {
    for (const p of (await log(page.request)).proposals)
      if (p.watcher !== null && !before.has(p.run))
        await page.request.delete(`/api/alerts/${p.watcher}`);
  }
});
