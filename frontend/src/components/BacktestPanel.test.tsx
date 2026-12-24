import { act, screen, waitFor, within } from '@testing-library/react';
import { DEFAULT_COSTS } from '../api/backtest.ts';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import type { Strategy } from '../api/strategies.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { usePanelWidthStore } from '../store/panelWidthStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { captureDownloads } from '../test/downloads.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { BacktestPanel } from './BacktestPanel.tsx';

const STRATEGY: Strategy = { kind: 'python', profile: 'position', module: 'm', description: '' };
const QUERY = {
  symbol: 'AAPL',
  interval: '1D',
  strategy: STRATEGY,
  settings: { ...DEFAULT_COSTS, capital: 100_000, cost_pct: 0.05 },
  start: null,
  until: null,
};

const metrics = (cagr: number) => ({
  net_profit: cagr * 1e5,
  total_return: cagr,
  cagr,
  volatility: null,
  sharpe: 1.2,
  sortino: null,
  max_drawdown: -0.1,
  max_drawdown_bars: 3,
  calmar: null,
  trades: 2,
  win_rate: 0.5,
  profit_factor: 2,
  expectancy: 0.02,
  avg_r: null,
  exposure: 0.5,
});

const stats = (trades: number, winRate: number | null) => ({
  trades,
  net_profit: trades * 1000,
  win_rate: winRate,
  profit_factor: null,
  avg_return: 0.02,
  avg_win: 0.1,
  avg_loss: -0.06,
  best: 0.1,
  worst: -0.06,
  avg_bars: 2,
});

const trade = (side: string, entry: string, exit: string, ret: number, pnl: number) => ({
  side,
  entry_time: entry,
  entry_price: 100,
  exit_time: exit,
  exit_price: 100 * (1 + ret),
  reason: 'exit',
  bars: 2,
  pnl,
  ret,
  r_multiple: null,
  mae: -0.02,
  mfe: 0.12,
});

const BODY = {
  symbol: 'AAPL',
  interval: '1D',
  bars: 5,
  max_trades: 10,
  reversal_window: 20,
  strategy: metrics(0.08),
  buy_and_hold: metrics(0.05),
  hindsight: { net_profit: 0, total_return: 0, cagr: null },
  decisions: {
    skipped_by_cap: 0,
    conflicts: 0,
    conflict_long: 0,
    conflict_short: 0,
    conflict_none: 0,
    opposite: 0,
    reversed: 0,
    closed: 0,
    held: 0,
    scores: {},
  },
  open_at_end: false,
  sides: { all: stats(2, 0.5), long: stats(1, 1), short: stats(1, 0) },
  months: [
    { year: 2020, month: 12, strategy: 0.04, buy_and_hold: 0.01 },
    { year: 2021, month: 1, strategy: -0.03, buy_and_hold: 0.02 },
  ],
  trades: [
    trade('long', '2020-12-29', '2020-12-31', 0.1, 10_000),
    trade('short', '2021-01-04', '2021-01-05', -0.06, -6_600),
  ],
  time: ['2020-12-29', '2020-12-30', '2020-12-31', '2021-01-04', '2021-01-05'],
  days: [18625, 18626, 18627, 18631, 18632],
  equity: [100_000, 104_000, 110_000, 107_000, 103_400],
  buy_and_hold_equity: [100_000, 100_500, 101_000, 102_000, 103_000],
  drawdowns: {
    // The peak of 31/12 is not back by the last bar: −6% over two sessions, five calendar days.
    strategy: [
      {
        start: '2020-12-31',
        trough: '2021-01-05',
        recovery: null,
        start_index: 2,
        trough_index: 4,
        end_index: 4,
        depth: 103_400 / 110_000 - 1,
        trading_days_down: 2,
        trading_days_to_recover: null,
        trading_days: 2,
        calendar_days_down: 5,
        calendar_days_to_recover: null,
        calendar_days: 5,
      },
    ],
    buy_and_hold: [],
  },
  rolling: {
    days: ['2020-12-29', '2020-12-30', '2020-12-31', '2021-01-04', '2021-01-05'],
    periods: 252,
    windows: [63, 126, 252].map((window) => ({
      window,
      sharpe: [null, null, null, null, null],
      buy_and_hold_sharpe: [null, null, null, null, null],
      volatility: [null, null, null, null, null],
      buy_and_hold_volatility: [null, null, null, null, null],
      beta: [null, null, null, null, null],
    })),
  },
};

/** A run of 64 sessions: the 63-session window's statistics on its last two. */
const LONG_ROLLING = {
  days: Array.from({ length: 64 }, (_, i) =>
    new Date(Date.UTC(2021, 0, 4 + i)).toISOString().slice(0, 10),
  ),
  periods: 252,
  windows: [63, 126, 252].map((window) => {
    const tail = (a: number, b: number) =>
      window === 63 ? [...Array<null>(62).fill(null), a, b] : Array<null>(64).fill(null);
    return {
      window,
      sharpe: tail(1.2, 1.5),
      buy_and_hold_sharpe: tail(0.4, 0.5),
      volatility: tail(0.21, 0.2),
      buy_and_hold_volatility: tail(0.18, 0.19),
      beta: tail(0.7, 0.75),
    };
  }),
};

describe('BacktestPanel', () => {
  beforeEach(() => {
    useChartStore.setState({ symbol: 'NVDA', interval: '1D' });
    useStrategyStore.setState({
      run: { query: QUERY, split: '2021-01-04' },
      resultsOpen: true,
      resultsTab: 'overview', // the store keeps the tab last chosen
      sweep: null,
      walk: null,
      luck: null,
      compare: null,
    });
    stubApi({ '/api/backtest': { body: BODY } });
  });

  it('shows the equity, the trades by side, every trade and the months', async () => {
    const user = userEvent.setup();
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    expect(await within(panel).findByRole('img')).toHaveAccessibleName(
      /strategy ended at 103,400\.00, buy-and-hold at 103,000\.00; deepest drawdown −6\.00% against 0\.00%/,
    );
    expect(panel).toHaveTextContent('Out of sample →');
    expect(panel).toHaveTextContent(
      'AAPL · 1D · 5 bars · 0.05% a fill · out of sample from 04/01/2021',
    );

    await user.click(within(panel).getByRole('tab', { name: 'Performance' }));
    const sides = within(panel).getByRole('table', { name: 'Trades by side' });
    expect(within(sides).getByRole('row', { name: /Win rate/ })).toHaveTextContent(
      'Win rate50.00%100.00%0.00%',
    );
    expect(within(panel).getByRole('table', { name: 'Performance' })).toHaveTextContent(
      'Sharpe1.201.20',
    );

    await user.click(within(panel).getByRole('tab', { name: 'Trades' }));
    const trades = within(panel).getByRole('table', { name: 'Trades' });
    const rows = within(trades).getAllByRole('row');
    expect(rows[2]).toHaveTextContent('−6,600.00−6.00%+3,400.00'); // its P&L, return and the running total
    await user.click(within(trades).getByRole('button', { name: 'Show trade 2 on the chart' }));
    expect(useChartStore.getState().symbol).toBe('AAPL'); // the run's symbol first
    expect(useChartDataStore.getState().focus?.time).toBe('2021-01-04');

    await user.click(within(panel).getByRole('tab', { name: 'Calendar' }));
    const months = within(panel).getByRole('table', { name: 'Monthly returns' });
    expect(within(months).getByRole('row', { name: /2020/ })).toHaveTextContent('+4.00%');
    expect(
      within(months).getByTitle('Jan 2021: strategy −3.00%, buy & hold +2.00%'),
    ).toHaveTextContent('−3.00%');
    // The days, each against the day before's last equity (the capital for the first).
    expect(
      within(panel).getByRole('img', {
        name: /^Daily returns 2020: 3 sessions, 2 up; best \+5.77% on 31\/12\/2020/,
      }),
    ).toBeInTheDocument();
    expect(
      within(panel).getByText('05/01/2021: strategy −3.36%, buy & hold +0.98%'),
    ).toBeInTheDocument();

    await user.click(within(panel).getByRole('button', { name: 'Close the results' }));
    await waitFor(() => {
      expect(screen.queryByRole('region', { name: 'Results panel' })).not.toBeInTheDocument();
    });
  });

  it('downloads the trades and the equity at full precision, named by symbol, interval and strategy', async () => {
    const user = userEvent.setup();
    const files = captureDownloads();
    useStrategyStore.setState({
      current: { source: 'saved', name: 'My MA', revision: 1, strategy: STRATEGY },
    });
    stubApi({
      '/api/backtest': {
        body: { ...BODY, equity: [...BODY.equity.slice(0, 4), 103_400.123456789] },
      },
    });
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    await within(panel).findByRole('img');
    await user.click(within(panel).getByRole('button', { name: 'Download CSV: equity' }));
    await user.click(within(panel).getByRole('tab', { name: 'Trades' }));
    await user.click(within(panel).getByRole('button', { name: 'Download CSV: trades' }));
    files.restore();
    expect(files.names()).toEqual([
      expect.stringMatching(/^AAPL_1D_equity_My-MA_\d{4}-\d{2}-\d{2}\.csv$/),
      expect.stringMatching(/^AAPL_1D_trades_My-MA_\d{4}-\d{2}-\d{2}\.csv$/),
    ]);
    const equity = (await files.text(0)).split('\r\n');
    expect(equity[0]).toBe('time,equity,buy_and_hold_equity,exchange_tz');
    expect(equity[5]).toBe('2021-01-05,103400.123456789,103000,');
    const trades = (await files.text(1)).split('\r\n');
    expect(trades[2]).toBe('short,2021-01-04,100,2021-01-05,94,exit,2,-6600,-0.06,,-0.02,0.12,');
  });

  it('lists the deepest periods under water and marks them on the strip', async () => {
    const user = userEvent.setup();
    const files = captureDownloads();
    useStrategyStore.setState({
      current: { source: 'saved', name: 'My MA', revision: 1, strategy: STRATEGY },
    });
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    await within(panel).findByRole('img');
    // The strip's shade names the period in its tooltip.
    expect(panel.querySelector('rect > title')).toHaveTextContent('−6.00% from 31/12/2020 to now');

    await user.click(within(panel).getByRole('tab', { name: 'Risk over time' }));
    const table = within(panel).getByRole('table', { name: 'Strategy drawdown periods' });
    const row = within(table).getAllByRole('row')[1];
    expect(row).toHaveTextContent('31/12/202005/01/2021not yet−6.00%2not yet2');
    expect(within(table).getAllByTitle('5 calendar days')).toHaveLength(2);
    expect(panel).toHaveTextContent('Buy & hold: never under water.');
    // Five sessions: no window of 63 fits.
    expect(panel).toHaveTextContent('The window needs 63 sessions; the run has 5.');
    await user.click(within(panel).getByRole('radio', { name: '252' }));
    expect(panel).toHaveTextContent('The window needs 252 sessions; the run has 5.');

    await user.click(within(panel).getByRole('button', { name: 'Download CSV: drawdowns' }));
    files.restore();
    expect(files.names()).toEqual([
      expect.stringMatching(/^AAPL_1D_drawdowns_My-MA_\d{4}-\d{2}-\d{2}\.csv$/),
    ]);
    const lines = (await files.text(0)).split('\r\n');
    expect(lines[0]).toBe(
      'series,start,trough,recovery,depth,trading_days_down,trading_days_to_recover,trading_days,' +
        'calendar_days_down,calendar_days_to_recover,calendar_days,exchange_tz',
    );
    expect(lines[1]).toBe(
      `strategy,2020-12-31,2021-01-05,,${String(103_400 / 110_000 - 1)},2,,2,5,,5,`,
    );
  });

  it('draws the rolling Sharpe, volatility and beta of the window chosen', async () => {
    const user = userEvent.setup();
    useStrategyStore.setState({ resultsTab: 'risk' });
    stubApi({ '/api/backtest': { body: { ...BODY, rolling: LONG_ROLLING } } });
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    expect(
      await within(panel).findByRole('img', {
        name: 'Rolling Sharpe (63 sessions) at the last: Strategy 1.50 · Buy & hold 0.50',
      }),
    ).toBeInTheDocument();
    expect(
      within(panel).getByRole('img', {
        name: 'Rolling volatility (63 sessions) at the last: Strategy 20.00% · Buy & hold 19.00%',
      }),
    ).toBeInTheDocument();
    // No buy-and-hold line on the beta: against itself it is always 1.
    expect(
      within(panel).getByRole('img', {
        name: 'Rolling beta to buy & hold (63 sessions) at the last: Strategy 0.75',
      }),
    ).toBeInTheDocument();
    await user.click(within(panel).getByRole('radio', { name: '126' }));
    expect(panel).toHaveTextContent('The window needs 126 sessions; the run has 64.');
  });

  it('says weekly and monthly bars have no sessions to roll over', async () => {
    useStrategyStore.setState({ resultsTab: 'risk' });
    stubApi({ '/api/backtest': { body: { ...BODY, interval: '1W', rolling: null } } });
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    expect(
      await within(panel).findByText('Weekly and monthly bars have no sessions to roll over.'),
    ).toBeInTheDocument();
  });

  it('stays closed without a run', () => {
    useStrategyStore.setState({ run: null, resultsOpen: true });
    renderWithQuery(<BacktestPanel />);
    expect(screen.queryByRole('region', { name: 'Results panel' })).not.toBeInTheDocument();
  });

  it('keeps room for the chart whatever height was saved', () => {
    usePanelWidthStore.setState({ results: 5_000 });
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    expect(panel.style.height).toBe(`${String(window.innerHeight - 200)}px`);
    usePanelWidthStore.setState({ results: 300 });
  });

  it('draws a log scale of a 30-fold rise with finite coordinates', async () => {
    const user = userEvent.setup();
    const rise = Array.from({ length: 50 }, (_, i) => 100_000 * 30 ** (i / 49));
    stubApi({
      '/api/backtest': {
        body: {
          ...BODY,
          time: rise.map((_, i) => `2020-01-${String(1 + (i % 28)).padStart(2, '0')}`),
          equity: rise,
          buy_and_hold_equity: rise.map((v) => v / 2),
        },
      },
    });
    renderWithQuery(<BacktestPanel />);
    const chart = await screen.findByRole('img');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Scale' }), 'log');
    expect(chart.innerHTML).not.toMatch(/NaN|Infinity/);
    const ticks = [...chart.querySelectorAll('text')].map((t) => t.textContent);
    expect(ticks.some((t) => t === '0')).toBe(false); // no zero tick on a log scale
  });

  it('heads every run tab with the key numbers, formatted as the Performance table', async () => {
    const user = userEvent.setup();
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    const strip = await within(panel).findByLabelText('Key numbers');
    await user.click(within(panel).getByRole('tab', { name: 'Performance' }));
    const table = within(panel).getByRole('table', { name: 'Performance' });
    for (const label of ['Net profit', 'Net annual return', 'Sharpe', 'Max drawdown', 'Trades']) {
      const [, mine, held] = within(table)
        .getByRole('row', { name: new RegExp(`^${label}`) })
        .querySelectorAll('th, td');
      const kpi = within(strip).getByText(label).parentElement;
      expect(kpi?.querySelectorAll('dd')[0]?.textContent).toBe(mine?.textContent);
      expect(kpi?.querySelectorAll('dd')[1]?.textContent).toBe(
        `Buy & hold ${held?.textContent ?? ''}`,
      );
    }
    for (const tab of ['Overview', 'Trades', 'Calendar']) {
      await user.click(within(panel).getByRole('tab', { name: tab }));
      expect(within(panel).getByLabelText('Key numbers')).toBeInTheDocument();
    }
  });

  it('says which scale Auto drew and why', async () => {
    const flat = Array.from({ length: 50 }, (_, i) => 100_000 + i);
    const rise = Array.from({ length: 50 }, (_, i) => 100_000 * 30 ** (i / 49));
    stubApi({
      '/api/backtest': {
        body: {
          ...BODY,
          time: rise.map((_, i) => i * 86_400),
          days: rise.map((_, i) => i),
          equity: flat,
          buy_and_hold_equity: rise,
        },
      },
    });
    renderWithQuery(<BacktestPanel />);
    expect(
      await screen.findByText('Log: the strategy would fill under ¼ of a linear axis'),
    ).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'Scale' })).toHaveValue('auto');
  });
});

/** A saved run as `GET /api/backtest/runs/{id}` gives it (XY2). */
const saved = (id: number, capital: number, equity: number[]) => ({
  id,
  ran_at: '2026-12-17T10:00:00+02:00',
  name: id === 7 ? 'Mine' : null,
  kept: id === 7,
  size: 1000,
  summary: {
    symbol: 'AAPL',
    interval: '1D',
    strategy: 'm',
    first: '2020-12-29',
    last: '2021-01-05',
    bars: 5,
    capital,
    total_return: 0.03,
    buy_and_hold_return: 0.03,
    code: null,
  },
  request: { ...QUERY, settings: { ...QUERY.settings, capital }, history_limit: null },
  response: { ...BODY, equity },
});

describe('BacktestPanel, saved runs (XY2)', () => {
  let asked: string[];
  beforeEach(() => {
    asked = [];
    useStrategyStore.setState({
      run: { query: QUERY, split: null, saved: 7 },
      resultsOpen: true,
      resultsTab: 'overview',
      sweep: null,
      walk: null,
      luck: null,
      compare: null,
    });
    stubApi({
      '/api/backtest': (url) => {
        asked.push(url.pathname);
        return jsonResponse(BODY);
      },
      '/api/backtest/runs/7': { body: saved(7, 100_000, BODY.equity) },
      '/api/backtest/runs/8': {
        body: saved(8, 50_000, [50_000, 51_000, 52_000, 51_000, 55_000]),
      },
    });
  });

  it('opens a saved run as it was, without running it again', async () => {
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    expect(await within(panel).findByRole('img')).toHaveAccessibleName(
      /strategy ended at 103,400\.00/,
    );
    expect(panel).toHaveTextContent('Saved run · AAPL · 1D · 5 bars');
    expect(asked).toEqual([]); // never run again: no trial, no new row
    // The form holds another capital: a saved run is not its results (UI1).
    act(() => {
      const { settings } = useStrategyStore.getState();
      useStrategyStore.setState({ settings: { ...settings, capital: 1 } });
    });
    expect(panel).not.toHaveTextContent('changed since this run');
  });

  it('is not cut by a replay of its bars: that would run it again on today’s bars', async () => {
    useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: '2020-12-31' });
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    expect(await within(panel).findByRole('img')).toHaveAccessibleName(
      /strategy ended at 103,400\.00/,
    );
    await new Promise((resolve) => setTimeout(resolve, 300)); // past the cursor's debounce
    expect(panel).not.toHaveTextContent('to the replay’s bar');
    expect(asked).toEqual([]);
    useReplayStore.setState(useReplayStore.getInitialState());
  });

  it('compares two saved runs: returns on one axis, B − A and what differs', async () => {
    useStrategyStore.getState().showCompare([7, 8]);
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    expect(within(panel).getByRole('tab', { name: 'Compare' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(await within(panel).findByRole('img')).toHaveAccessibleName(
      /A Mine · AAPL 1D ended at 3\.40%, B m · AAPL 1D at 10\.00%/,
    );
    const metricsTable = within(panel).getByRole('table', { name: 'Compared metrics' });
    expect(within(metricsTable).getByRole('row', { name: /Trades/ })).toHaveTextContent(
      'Trades220',
    );
    const differs = within(panel).getByRole('table', { name: 'Settings that differ' });
    expect(differs).toHaveTextContent('settings.capital100,000.0050,000.00');
    expect(asked).toEqual([]);
  });

  it('says so when a compared run was deleted since', async () => {
    useStrategyStore.getState().showCompare([7, 9]);
    renderWithQuery(<BacktestPanel />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Cannot compare');
  });
});
