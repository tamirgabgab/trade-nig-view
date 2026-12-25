import { expect, type APIRequestContext } from '@playwright/test';

/**
 * A long-term model for the Agents view's specs (AG1b, AG2) and the guide's walk and pictures:
 * a leaderboard run on three synthetic symbols whose drift persists for years (the backend's
 * planted edge: the trend families find it), saved as the leaderboard saves a row. `removeModel`
 * deletes the model, its symbols and every agent and account, and fails when a delete does.
 */
const BOARD = '/api/leaderboard/long_term';
const PORTFOLIO = '/api/trend-portfolio';
export const SYMBOLS = [1, 2, 3].map((k) => `SYN:E2EREV${String(k)}`);
/** The suffix a saved model's name has when it does not beat buy-and-hold. */
export const NO_EDGE = '(does not beat buy-and-hold)';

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
  rows: object[];
}

/** The leaderboard's rows on the synthetic symbols, best first. */
async function run(request: APIRequestContext): Promise<object[]> {
  for (const [k, symbol] of SYMBOLS.entries()) await synthetic(request, symbol, k + 1);
  return walk(request, BOARD, { symbols: SYMBOLS });
}

/** A board's run on its defaults but `over`, to its end. */
async function walk(request: APIRequestContext, url: string, over: object): Promise<object[]> {
  const board = (await (await request.get(url)).json()) as { defaults: object };
  const started = await request.post(`${url}/run`, { data: { ...board.defaults, ...over } });
  expect(started.ok(), await started.text()).toBe(true);
  let done: Run | undefined;
  await expect
    .poll(
      async () => {
        done = ((await (await request.get(url)).json()) as { run: Run }).run;
        return done.status;
      },
      { timeout: 150_000, intervals: [1000] },
    )
    .not.toBe('running');
  if (done?.status !== 'done' || done.rows.length === 0) {
    throw new Error(`run: ${String(done?.error)}`);
  }
  return done.rows;
}

async function save(request: APIRequestContext, row: object): Promise<string> {
  const saved = await request.post(`${BOARD}/save`, { data: row });
  expect(saved.ok(), await saved.text()).toBe(true);
  return ((await saved.json()) as { name: string }).name;
}

export async function deleteStrategy(request: APIRequestContext, name: string) {
  const path = `/api/strategies/${encodeURIComponent(name)}`;
  const { revision } = (await (await request.get(path)).json()) as { revision: number };
  const gone = await request.delete(`${path}?revision=${String(revision)}`);
  expect(gone.ok(), await gone.text()).toBe(true);
}

/** The top row saved; resolves to its name (it may not beat buy-and-hold). */
export async function saveModel(request: APIRequestContext): Promise<string> {
  const [top] = await run(request);
  if (top === undefined) throw new Error('run: no row');
  return save(request, top);
}

/** The best row that beats buy-and-hold, saved (the rows tried before it are deleted). */
export async function saveEdgeModel(request: APIRequestContext): Promise<string> {
  for (const row of (await run(request)).slice(0, 6)) {
    const name = await save(request, row);
    if (!name.endsWith(NO_EDGE)) return name;
    await deleteStrategy(request, name);
  }
  throw new Error('No long-term row beats buy-and-hold on the synthetic symbols');
}

/** Every agent and account (an account retired first), the model and its symbols, deleted; fails
 * when a delete does. */
export async function removeModel(request: APIRequestContext, name: string | null) {
  const agents = (await (await request.get('/api/agents')).json()) as { id: string }[];
  for (const { id } of agents) {
    // A live account is deleted only once retired; retiring a retired one is refused, harmlessly.
    await request.post(`/api/accounts/${id}/retire`, { data: { reason: 'The test is over' } });
    const { revision } = (await (await request.get(`/api/agents/${id}`)).json()) as {
      revision: number;
    };
    const gone = await request.delete(`/api/agents/${id}?revision=${String(revision)}`);
    expect(gone.ok(), await gone.text()).toBe(true);
  }
  if (name !== null) await deleteStrategy(request, name);
  for (const symbol of SYMBOLS) {
    const found = await request.get(`/api/synthetic/${symbol}`);
    if (found.status() === 404) continue;
    const { revision } = (await found.json()) as { revision: number };
    const gone = await request.delete(`/api/synthetic/${symbol}?revision=${String(revision)}`);
    expect(gone.ok(), await gone.text()).toBe(true);
  }
}

/** A paper account on the Portfolio board's Fixed row, as the app opens it, moved to a start in the
 *  past: the clock's own account would be flat until the next session. */
export async function pastTrendAccount(request: APIRequestContext) {
  const post = async (url: string, data: unknown) => {
    const r = await request.post(url, { data });
    if (!r.ok()) throw new Error(await r.text());
    return (await r.json()) as { id: string };
  };
  const board = (await (await request.get(PORTFOLIO)).json()) as { run: Run | null };
  // The e2e data's funds and JPM share their days, from 2021: shorter windows fit them.
  const symbols = ['SPY', 'XLK', 'XLF', 'JPM'];
  if (board.run?.status !== 'done')
    await walk(request, PORTFOLIO, { symbols, in_sample_years: 1, out_of_sample_years: 0.5 });
  const name = 'Trend portfolio, Fixed';
  const opened = await post('/api/accounts/trend', { name, way: 'fixed' });
  const { definition } = (await (await request.get(`/api/agents/${opened.id}`)).json()) as {
    definition: { account: { capital: number }; settings: object };
  };
  await removeModel(request, null);
  const rate = 3.063; // the Bank of Israel's of that day
  const past = {
    ...definition,
    start: '2026-10-01',
    settings: { ...definition.settings, capital: definition.account.capital / rate },
    account: { ...definition.account, rate, rate_day: '2026-09-30' },
  };
  const { id } = await post('/api/agents', { name, definition: past });
  await post(`/api/agents/${id}/run`, { cursor: null });
}
