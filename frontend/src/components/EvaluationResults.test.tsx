import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { DEFAULT_COSTS } from '../api/backtest.ts';
import type { SweepQuery, WalkQuery } from '../api/evaluate.ts';
import type { Strategy } from '../api/strategies.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { BacktestPanel } from './BacktestPanel.tsx';

const STRATEGY: Strategy = { kind: 'python', profile: 'position', module: 'm', description: '' };
const BASE = {
  symbol: 'AAPL',
  interval: null,
  strategy: STRATEGY,
  settings: DEFAULT_COSTS,
  start: null,
  until: null,
};
const AXIS = { path: ['params', 'n'], min: 10, max: 20, step: 10 };
const SWEEP: SweepQuery = {
  ...BASE,
  axes: [AXIS, { ...AXIS, path: ['params', 'k'] }],
  metric: 'sharpe',
  name: 'M',
};
const WALK: WalkQuery = {
  ...SWEEP,
  axes: [],
  in_sample_years: 3,
  out_of_sample_years: 1,
  anchored: false,
};

const metrics = (sharpe: number | null, total = 0.1) => ({
  net_profit: total * 1e5,
  total_return: total,
  cagr: total / 2,
  volatility: null,
  sharpe,
  sortino: null,
  max_drawdown: -0.1,
  max_drawdown_bars: 3,
  calmar: null,
  trades: 4,
  win_rate: 0.5,
  profit_factor: 1.5,
  expectancy: null,
  avg_r: null,
  exposure: 0.5,
});

const idea = (name: string, warnings: string[]) => ({
  id: 'x',
  revision: 1,
  tried: 1,
  idea: { name, warnings },
});

const SWEPT = {
  symbol: 'AAPL',
  interval: '1D',
  first: '2015-01-02',
  last: '2024-12-31',
  bars: 2500,
  metric: 'sharpe',
  axes: [
    { what: 'm n', path: ['params', 'n'], base: 10, integer: true, values: [10, 20] },
    { what: 'm k', path: ['params', 'k'], base: 10, integer: true, values: [10, 20] },
  ],
  cells: [
    { values: [10, 10], metrics: metrics(0.5), error: null },
    { values: [10, 20], metrics: metrics(-0.2), error: null },
    { values: [20, 10], metrics: metrics(1.1), error: null },
    { values: [20, 20], metrics: null, error: 'n 20 with k 20 cannot run' },
  ],
  best: 2,
  neighbors: 0.5,
  pbo: 0.25,
  buy_and_hold: metrics(0.7),
  trials: 9,
  deflated_sharpe: 0.62,
  idea: idea('M, swept', []),
};

const WALKED = {
  symbol: 'AAPL',
  interval: '1D',
  metric: 'sharpe',
  anchored: false,
  axes: [{ what: 'm n', path: ['params', 'n'], base: 10, integer: true, values: [5, 10, 15] }],
  points: 3,
  windows: [
    {
      in_sample_first: '2015-01-02',
      first: '2018-01-02',
      last: '2018-12-31',
      values: [15],
      in_sample: metrics(1.2),
      out_of_sample: metrics(0.3, 0.04),
      buy_and_hold: metrics(0.1, -0.06),
    },
  ],
  strategy: metrics(0.3, 0.04),
  buy_and_hold: metrics(0.1, -0.06),
  efficiency: 0.4,
  trials: 3,
  deflated_sharpe: 0.3,
  time: ['2018-01-02', '2018-12-31'],
  equity: [100_000, 104_000],
  buy_and_hold_equity: [100_000, 94_000],
  idea: idea('M, walk-forward', ['Out of sample it kept 40.0% of its in-sample annual return.']),
};

const spread = (p: number) => ({ p5: p - 0.1, p50: p, p95: p + 0.1 });
const resampled = {
  draws: 1000,
  cagr: spread(0.05),
  total_return: spread(0.5),
  max_drawdown: spread(-0.2),
  loss_share: 0.12,
};
const LUCK = {
  symbol: 'AAPL',
  interval: '1D',
  bars: 2500,
  by_trade: resampled,
  by_bar: null,
  block_bars: 21,
  probabilistic_sharpe: 0.91,
  deflated_sharpe: 0.91,
  trials: 1,
};

describe('the Evaluate tabs of the results panel', () => {
  beforeEach(() => {
    useStrategyStore.setState({
      run: null,
      resultsOpen: false,
      sweep: null,
      walk: null,
      luck: null,
    });
  });

  it('shows a sweep as a grid with its best point, then a walk-forward and the luck check', async () => {
    const posted: string[] = [];
    stubApi({
      '/api/evaluate/sweep': (url) => {
        posted.push(url.pathname);
        return jsonResponse(SWEPT);
      },
      '/api/evaluate/walk-forward': () => jsonResponse(WALKED),
      '/api/evaluate/luck': () => jsonResponse(LUCK),
    });
    const user = userEvent.setup();
    useStrategyStore.getState().showSweep(SWEEP);
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    expect(
      within(panel)
        .getAllByRole('tab')
        .map((t) => t.textContent),
    ).toEqual(['Sweep']);
    const grid = await within(panel).findByRole('table', { name: 'Sweep' });
    const rows = within(grid).getAllByRole('row');
    expect(rows[0]).toHaveTextContent('m n \\ m k1020');
    expect(rows[1]).toHaveTextContent('100.50-0.20');
    expect(rows[2]).toHaveTextContent('201.10×');
    const best = within(grid).getByText('1.10');
    expect(best).toHaveAttribute('aria-current', 'true');
    expect(best).toHaveAttribute(
      'title',
      'm n 20, m k 10: Sharpe 1.10, net annual return 5.00%, 4 trades',
    );
    expect(within(grid).getByText('×')).toHaveAttribute(
      'title',
      'm n 20, m k 20: n 20 with k 20 cannot run',
    );
    expect(panel).toHaveTextContent(
      'Best Sharpe: m n 20, m k 10, 1.10 (buy-and-hold: 0.70); its neighbours averaged 0.50.',
    );
    expect(panel).toHaveTextContent('Probability of backtest overfitting 25.00%');
    expect(panel).toHaveTextContent(
      'Deflated Sharpe 62.00% after 9 configurations of these rules tried on AAPL',
    );
    expect(panel).toHaveTextContent('Saved as the idea “M, swept” in the Research area.');
    expect(posted).toEqual(['/api/evaluate/sweep']);

    useStrategyStore.getState().showWalk(WALK);
    const windows = await within(panel).findByRole('table', { name: 'Windows' });
    expect(within(panel).getByRole('tab', { name: 'Walk-forward' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(within(windows).getAllByRole('row')[1]).toHaveTextContent(
      '02/01/201502/01/2018 to 31/12/2018151.204.00%-6.00%4',
    );
    expect(panel).toHaveTextContent(
      '1 windows of 1 year: each traded the point with the best Sharpe over the 3 years before it, of 3 points (m n)',
    );
    expect(panel).toHaveTextContent('Efficiency 40.00%');
    expect(within(panel).getByRole('list', { name: 'Walk-forward warnings' })).toHaveTextContent(
      'kept 40.0%',
    );
    expect(within(panel).getByRole('img')).toBeInTheDocument(); // the stitched equity

    useStrategyStore.getState().showLuck(BASE);
    const trades = await within(panel).findByRole('table', { name: 'The trades redrawn' });
    expect(within(trades).getAllByRole('row')[1]).toHaveTextContent(
      'Net annual return-5.00%5.00%15.00%',
    );
    expect(trades).toHaveTextContent('Draws that lost money12.00%');
    expect(panel).toHaveTextContent('Too few bars to redraw.');
    expect(panel).toHaveTextContent('Probabilistic Sharpe 91.00%');
    expect(panel).toHaveTextContent('1 configuration of these rules tried on AAPL');

    await user.click(within(panel).getByRole('tab', { name: 'Sweep' }));
    expect(within(panel).getByRole('table', { name: 'Sweep' })).toBeInTheDocument(); // kept
    expect(posted).toEqual(['/api/evaluate/sweep']); // not run again
  });

  it('says a sweep has no best point when no point has the metric', async () => {
    const none = { ...metrics(null), trades: 0 };
    stubApi({
      '/api/evaluate/sweep': () =>
        jsonResponse({
          ...SWEPT,
          cells: SWEPT.cells.map((c) => ({ ...c, metrics: c.metrics && none })),
          best: null,
          neighbors: null,
          deflated_sharpe: null,
          idea: null,
        }),
    });
    useStrategyStore.getState().showSweep(SWEEP);
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    expect(await within(panel).findByText(/No point has a Sharpe/)).toHaveTextContent(
      'No point has a Sharpe (no trades, or a flat run): there is no best point, and none was saved as an idea.',
    );
    expect(panel).not.toHaveTextContent('Best Sharpe');
  });

  it('says why an evaluation could not run', async () => {
    stubApi({
      '/api/evaluate/walk-forward': () =>
        jsonResponse(
          { title: 'Too few bars', status: 422, detail: 'Fewer bars than 3 years in sample' },
          422,
        ),
    });
    useStrategyStore.getState().showWalk(WALK);
    renderWithQuery(<BacktestPanel />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Fewer bars than 3 years in sample');
  });
});
