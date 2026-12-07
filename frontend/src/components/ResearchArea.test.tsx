import { screen, waitFor, within } from '@testing-library/react';
import { DEFAULT_CALC } from '../store/calcSettings.ts';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { DEFAULT_COSTS, type Metrics } from '../api/backtest.ts';
import type { IdeaOut } from '../api/ideas.ts';
import type { RulesStrategy } from '../api/strategies.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { ResearchArea } from './ResearchArea.tsx';

const STRATEGY: RulesStrategy = {
  kind: 'rules',
  profile: 'position',
  description: '',
  indicators: [{ id: 'rsi', params: { length: 10 }, interval: null }],
  long: {
    entry: [
      [{ left: { indicator: 0, output: 'rsi', ago: 0 }, op: 'lt', right: { value: 30, ago: 0 } }],
    ],
    exit: [],
    entry_fill: 'next_open',
    exit_fill: 'next_open',
  },
  short: { entry: [], exit: [], entry_fill: 'next_open', exit_fill: 'next_open' },
  filters: [],
};

const metrics = (cagr: number): Metrics => ({
  net_profit: cagr * 1e6,
  total_return: cagr * 10,
  cagr,
  volatility: null,
  sharpe: 0.8,
  sortino: null,
  max_drawdown: -0.2,
  max_drawdown_bars: 10,
  calmar: null,
  trades: 12,
  win_rate: 0.5,
  profit_factor: 1.4,
  expectancy: null,
  avg_r: null,
  exposure: 0.4,
});

const IDEA: IdeaOut = {
  id: 'i1',
  revision: 1,
  tried: 6,
  idea: {
    goal: 'Fewer trades, smaller drawdowns',
    symbol: 'AAPL',
    interval: '1D',
    settings: { ...DEFAULT_COSTS, decide_after: 5, reversal_window: null, calc: DEFAULT_CALC },
    split: {
      first: '2015-01-02',
      in_sample_until: '2021-12-31',
      split: '2022-01-03',
      last: '2024-12-31',
      in_sample_bars: 1762,
      out_of_sample_bars: 755,
      holdout_pct: 30,
    },
    name: 'RSI 10',
    summary: 'קנייה כשה-RSI(10) מתחת ל-30',
    why: 'Buys dips inside the trend.',
    risks: ['A long fall keeps it below 30.'],
    strategy: STRATEGY,
    error: null,
    in_sample: { strategy: metrics(0.12), buy_and_hold: metrics(0.1) },
    out_of_sample: { strategy: metrics(0.02), buy_and_hold: metrics(0.08) },
    warnings: ['Out of sample it trailed buy-and-hold (2.0% against 8.0% a year).'],
    model: 'claude-opus-5-5',
    source: 'claude',
  },
};

const FAILED: IdeaOut = {
  ...IDEA,
  id: 'i2',
  idea: {
    ...IDEA.idea,
    name: 'Nothing',
    strategy: null,
    error: "Unknown indicator 'no_such'",
    in_sample: null,
    out_of_sample: null,
    warnings: [],
  },
};

const INFO = { enabled: true, models: [{ id: 'claude-opus-5-5', label: 'Claude Opus 5.5' }] };
const USAGE = {
  model: 'claude-opus-5-5',
  calls: 1,
  input_tokens: 9000,
  output_tokens: 3000,
  cache_read_tokens: 0,
  cache_write_tokens: 0,
  cost_usd: 0.1,
};

const SWEPT: IdeaOut = {
  ...IDEA,
  id: 'i3',
  tried: 1,
  idea: {
    ...IDEA.idea,
    goal: 'Sweep of breakout length',
    source: 'sweep',
    split: null,
    first: '2015-01-02',
    last: '2024-12-31',
    name: 'Breakout, swept',
    summary: 'breakout length 30 (was 20)',
    strategy: {
      kind: 'python',
      profile: 'position',
      module: 'breakout',
      params: { length: 30 },
      description: '',
    },
    in_sample: { strategy: metrics(0.09), buy_and_hold: metrics(0.08) },
    out_of_sample: null,
    warnings: ['All 9 points ran on the same bars, none held out: run a walk-forward.'],
    model: '',
    trials: 9,
    deflated_sharpe: 0.42,
  },
};

describe('ResearchArea', () => {
  beforeEach(() => {
    useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
    useStrategyStore.setState({
      profile: 'position',
      settings: { ...DEFAULT_COSTS, capital: 50000, cost_pct: 0.2 },
      current: {
        source: 'saved',
        name: 'Mine',
        revision: 1,
        strategy: STRATEGY,
        range: { start: '2015-01-01', until: null },
      },
    });
  });

  it('proposes ideas toward a goal and shows each one in and out of sample', async () => {
    const posted: unknown[] = [];
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/ideas/propose': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse({ ideas: [IDEA, FAILED], usage: USAGE });
      },
      '/api/ideas': () => jsonResponse(posted.length > 0 ? [IDEA, FAILED] : []),
    });
    const onUse = vi.fn();
    const user = userEvent.setup();
    renderWithQuery(<ResearchArea onUse={onUse} />);
    await user.type(
      await screen.findByRole('textbox', { name: 'Your goal' }),
      'Fewer trades, smaller drawdowns',
    );
    await user.selectOptions(screen.getByLabelText('Number of ideas'), '4');
    await user.click(screen.getByRole('button', { name: 'Propose ideas' }));

    const card = await screen.findByRole('region', { name: 'Idea: RSI 10' });
    expect(posted[0]).toMatchObject({
      goal: 'Fewer trades, smaller drawdowns',
      count: 4,
      symbol: 'AAPL',
      profile: 'position',
      start: '2015-01-01',
      until: null,
      base: STRATEGY,
      settings: { ...DEFAULT_COSTS, capital: 50000, cost_pct: 0.2 }, // the backtest's
      model: 'claude-opus-5-5',
      effort: 'medium',
    });
    expect(card).toHaveTextContent('AAPL, 1D bars, 0.05% a fill'); // the idea's own
    expect(card).toHaveTextContent('6 ideas tried for this goal on AAPL (failed and deleted ones');
    expect(card).toHaveTextContent('קנייה כשה-RSI(10) מתחת ל-30');
    expect(card).toHaveTextContent('A long fall keeps it below 30.');
    const row = (name: string) =>
      within(within(card).getByRole('table', { name })).getByRole('row', { name: /annual/ });
    expect(row('RSI 10: in sample')).toHaveTextContent('Net annual return+12.00%+10.00%');
    expect(row('RSI 10: out of sample')).toHaveTextContent('Net annual return+2.00%+8.00%');
    expect(card).toHaveTextContent(
      'In sample: 02/01/2015 to 31/12/2021 (1762 bars), the results Claude saw',
    );
    expect(card).toHaveTextContent(
      'Out of sample: 03/01/2022 to 31/12/2024 (755 bars), never sent to Claude',
    );
    expect(within(card).getByRole('list', { name: 'Warnings' })).toHaveTextContent(
      'trailed buy-and-hold',
    );
    expect(screen.getByRole('region', { name: 'Idea: Nothing' })).toHaveTextContent(
      "Not tested: Unknown indicator 'no_such'",
    );
    expect(screen.getByText(/9,000 in · 3,000 out · 0 from cache/)).toBeInTheDocument();

    await user.click(within(card).getByRole('button', { name: 'Show on chart' }));
    const run = { symbol: 'AAPL', interval: '1D', start: '2015-01-02' };
    expect(onUse).toHaveBeenLastCalledWith(
      STRATEGY,
      'RSI 10',
      { ...run, end: '2024-12-31' },
      'Idea “RSI 10” in the tab: run the backtest.',
    );
    await user.click(within(card).getByRole('button', { name: 'Research deeper (in sample)' }));
    expect(onUse).toHaveBeenLastCalledWith(
      STRATEGY,
      'RSI 10',
      { ...run, end: '2021-12-31' },
      expect.stringContaining('in sample only, to 31/12/2021'),
    );
  });

  it('proposes without the strategy in the tab when unticked', async () => {
    const posted: unknown[] = [];
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/ideas/propose': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse({ ideas: [], usage: USAGE });
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<ResearchArea onUse={vi.fn()} />);
    await user.type(await screen.findByRole('textbox'), 'Something new');
    await user.click(screen.getByRole('checkbox', { name: 'From “Mine”' }));
    await user.click(screen.getByRole('button', { name: 'Propose ideas' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({ base: null, count: 3 });
  });

  it("shows a sweep's point with its trials, and walks an idea forward", async () => {
    stubApi({ '/api/ideas': () => jsonResponse([SWEPT, IDEA]) });
    const user = userEvent.setup();
    renderWithQuery(<ResearchArea onUse={vi.fn()} />);
    const card = await screen.findByRole('region', { name: 'Idea: Breakout, swept' });
    expect(card).toHaveTextContent(
      'Deflated Sharpe 42.00% after 9 configurations of these rules tried on AAPL',
    );
    expect(card).toHaveTextContent('The Python file breakout.py, with length 30.');
    expect(card).toHaveTextContent(
      'Whole range: 02/01/2015 to 31/12/2024, every point of the sweep ran on it',
    );
    expect(
      within(card).getByRole('table', { name: 'Breakout, swept: whole range' }),
    ).toBeInTheDocument();
    expect(within(card).queryByRole('button', { name: /Research deeper/ })).not.toBeInTheDocument();
    await user.click(within(card).getByRole('button', { name: 'Results' }));
    expect(useStrategyStore.getState().run).toMatchObject({
      query: { start: '2015-01-02', until: '2024-12-31', strategy: SWEPT.idea.strategy },
      split: null,
    });
    const claude = screen.getByRole('region', { name: 'Idea: RSI 10' });
    await user.click(within(claude).getByRole('button', { name: 'Walk-forward' }));
    expect(useStrategyStore.getState().walk).toEqual({
      symbol: 'AAPL',
      interval: '1D',
      strategy: STRATEGY,
      settings: IDEA.idea.settings,
      start: '2015-01-02',
      until: '2024-12-31',
      axes: [],
      metric: 'sharpe',
      name: 'RSI 10',
      in_sample_years: 3,
      out_of_sample_years: 1,
      anchored: false,
    });
    expect(useStrategyStore.getState().resultsTab).toBe('walk');
  });

  it('deletes an idea after asking, and lists the saved ones with Claude off', async () => {
    const deleted: string[] = [];
    stubApi({
      '/api/ideas': () => jsonResponse(deleted.length > 0 ? [] : [IDEA]),
      '/api/ideas/i1': (url) => {
        deleted.push(url.search);
        return Promise.resolve(new Response(null, { status: 204 }));
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<ResearchArea onUse={vi.fn()} />);
    const card = await screen.findByRole('region', { name: 'Idea: RSI 10' });
    // Claude off: no goal to ask with (the tab says it once, UX3); the saved ideas stay.
    expect(screen.queryByRole('textbox', { name: 'Your goal' })).toBeNull();
    await user.click(within(card).getByRole('button', { name: 'Delete idea' }));
    expect(deleted).toEqual([]); // asked first
    await user.click(
      within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Delete idea' }),
    );
    await waitFor(() => {
      expect(deleted).toEqual(['?revision=1']);
    });
    await waitFor(() => {
      expect(screen.queryByRole('region', { name: 'Idea: RSI 10' })).not.toBeInTheDocument();
    });
  });
});
