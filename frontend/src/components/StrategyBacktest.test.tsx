import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { withCalc } from '../api/calc.ts';
import { DEFAULT_COSTS, parseBacktest } from '../api/backtest.ts';
import type { Strategy } from '../api/strategies.ts';
import { useChartStore } from '../store/chartStore.ts';
import { BACKTESTS_DEFAULTS } from '../store/calcSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { jsonResponse, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { BacktestPanel } from './BacktestPanel.tsx';
import { StrategyBacktest } from './StrategyBacktest.tsx';

/** The tab's Backtest and the results panel under the chart: the numbers and what they rest on
 *  are shown there only (UX8), on its Performance tab here. */
const renderTab = () =>
  renderWithQuery(
    <>
      <StrategyBacktest strategy={STRATEGY} />
      <BacktestPanel />
    </>,
  );

const STATS = {
  trades: 0,
  net_profit: 0,
  win_rate: null,
  profit_factor: null,
  avg_return: null,
  avg_win: null,
  avg_loss: null,
  best: null,
  worst: null,
  avg_bars: null,
};

const metrics = (over: Record<string, unknown>) => ({
  net_profit: 0,
  total_return: 0,
  cagr: null,
  volatility: null,
  sharpe: null,
  sortino: null,
  max_drawdown: 0,
  max_drawdown_bars: 0,
  calmar: null,
  trades: 0,
  win_rate: null,
  profit_factor: null,
  expectancy: null,
  avg_r: null,
  exposure: 0,
  ...over,
});

const BODY = {
  symbol: 'AAPL',
  interval: '1D',
  bars: 5000,
  source: 'yahoo',
  max_trades: 10,
  reversal_window: 20,
  strategy: metrics({
    net_profit: 52000,
    cagr: 0.084,
    max_drawdown: -0.21,
    trades: 61,
    sharpe: 0.9,
  }),
  buy_and_hold: metrics({ net_profit: 120000, cagr: 0.11, max_drawdown: -0.5, trades: 1 }),
  hindsight: { net_profit: 90000, total_return: 0.9, cagr: 0.12 },
  decisions: {
    skipped_by_cap: 2,
    conflicts: 3,
    conflict_long: 1,
    conflict_short: 0,
    conflict_none: 2,
    opposite: 7,
    reversed: 4,
    closed: 1,
    held: 2,
    scores: { reverse: 0.1, close: -0.001, hold: 0.05 },
  },
  open_at_end: true,
  sides: { all: STATS, long: STATS, short: STATS },
  months: [],
  trades: [],
  time: ['2006-11-27', '2026-11-27'],
  equity: [],
  buy_and_hold_equity: [],
};

const PROFILES = [
  {
    id: 'position',
    label: 'Position',
    description: '',
    decision_intervals: ['1D'],
    context_intervals: ['1W'],
    cap_period: 'month',
    default_max_trades: 10,
    overnight: true,
  },
];

const STRATEGY: Strategy = { kind: 'python', profile: 'position', module: 'm', description: '' };

describe('StrategyBacktest', () => {
  let posted: unknown[] = [];

  beforeEach(() => {
    posted = [];
    // The dates belong to the strategy the tab works on.
    const current = { source: 'python' as const, name: 'm', revision: 0, strategy: STRATEGY };
    useStrategyStore.setState({
      profile: 'position',
      current,
      show: false,
      run: null,
      resultsOpen: false,
      settings: { ...DEFAULT_COSTS, capital: 100_000, cost_pct: 0.05 },
      costTyped: false,
      settingsTyped: false,
      costCoin: null,
      resultsTab: 'performance',
    });
    useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
    useSettingsStore.setState({ backtests: BACKTESTS_DEFAULTS });
    stubApi({
      '/api/strategy-profiles': { body: PROFILES },
      '/api/backtest': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse(BODY);
      },
    });
  });

  it('runs a failed backtest again when asked again (V5b-1)', async () => {
    let calls = 0;
    stubApi({
      '/api/strategy-profiles': { body: PROFILES },
      '/api/backtest': () => {
        calls += 1;
        return calls === 1 ? jsonResponse({ detail: 'Busy' }, 503) : jsonResponse(BODY);
      },
    });
    const user = userEvent.setup();
    renderTab();
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    expect((await screen.findAllByRole('alert')).length).toBeGreaterThan(0);
    // The same query again: its error is not the answer.
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    expect(await screen.findByRole('table', { name: 'Performance' })).toBeInTheDocument();
    expect(calls).toBe(2);
  });

  it('marks the results of an earlier form, not another symbol on the chart (UI1)', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/strategy-profiles': { body: PROFILES },
      '/api/symbols': {
        body: [...SYMBOLS, { ...SYMBOLS[1], symbol: 'BTC-USD', display: 'BTC', type: 'crypto' }],
      },
      '/api/backtest': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse(BODY);
      },
    });
    renderTab();
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    const table = await screen.findByRole('table', { name: 'Performance' });
    const stale = 'The strategy, its costs or its dates changed since this run.';
    expect(screen.queryByText(stale)).toBeNull();
    const capital = screen.getByLabelText('Capital');
    const type = async (value: string) => {
      await user.clear(capital);
      await user.type(capital, value);
      await user.tab();
    };

    await type('50000');
    expect(screen.getByText(stale)).toBeVisible();
    expect(table.closest('[data-stale]')).not.toBeNull();
    await type('100000');
    expect(screen.queryByText(stale)).toBeNull();
    // A coin on the chart changes the commission the form shows, not the run's.
    act(() => {
      useChartStore.setState({ symbol: 'BTC-USD' });
    });
    await waitFor(() => {
      expect(useStrategyStore.getState().settings.cost_pct).toBe(0.25);
    });
    expect(screen.queryByText(stale)).toBeNull();
    // Another default in Settings is another commission for the run's stock too.
    const { backtests } = useSettingsStore.getState();
    act(() => {
      useSettingsStore.setState({ backtests: { ...backtests, cost_pct: 0.2 } });
    });
    expect(screen.getByText(stale)).toBeVisible();
    act(() => {
      useSettingsStore.setState({ backtests });
    });
    // The chart back on the run's symbol while the panel that follows it is closed.
    act(() => {
      useStrategyStore.setState({ costCoin: true });
      useChartStore.setState({ symbol: 'AAPL' });
    });
    expect(screen.queryByText(stale)).toBeNull();
    act(() => {
      useChartStore.setState({ symbol: 'BTC-USD' });
    });
    // Run again runs the form on the run's symbol, at its commission.
    await type('50000');
    await user.click(screen.getByRole('button', { name: 'Run again' }));
    await waitFor(() => {
      expect(posted).toHaveLength(2);
    });
    expect(posted[1]).toMatchObject({
      symbol: 'AAPL',
      settings: { capital: 50_000, cost_pct: 0.05 },
    });
    expect(screen.queryByText(stale)).toBeNull();
  });

  it('one commission field: the default of the chart symbol until a number is typed', async () => {
    const user = userEvent.setup();
    const btc = { ...SYMBOLS[1], symbol: 'BTC-USD', display: 'BTC', type: 'crypto' };
    stubApi({
      '/api/strategy-profiles': { body: PROFILES },
      '/api/symbols': { body: [...SYMBOLS, btc] },
    });
    useChartStore.setState({ symbol: 'BTC-USD', interval: '1D' });
    renderTab();
    const field = screen.getByLabelText('Commission % a fill');
    await waitFor(() => {
      expect(field).toHaveValue(0.25); // crypto pays more a fill
    });
    useChartStore.setState({ symbol: 'AAPL' });
    await waitFor(() => {
      expect(field).toHaveValue(0.05); // a stock after it goes back to its own
    });
    await user.clear(field);
    await user.type(field, '0.1{Enter}');
    useChartStore.setState({ symbol: 'BTC-USD' });
    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe('BTC-USD');
    });
    expect(useStrategyStore.getState().settings.cost_pct).toBe(0.1); // a typed number stays
    expect(field).toHaveValue(0.1);
  });

  it('a form with a typed capital follows a coin or a stock, not a later change in Settings', async () => {
    const btc = { ...SYMBOLS[1], symbol: 'BTC-USD', display: 'BTC', type: 'crypto' };
    stubApi({
      '/api/strategy-profiles': { body: PROFILES },
      '/api/symbols': { body: [...SYMBOLS, btc] },
    });
    useStrategyStore.setState({ settingsTyped: true });
    renderTab();
    const field = screen.getByLabelText('Commission % a fill');
    useChartStore.setState({ symbol: 'BTC-USD' });
    await waitFor(() => {
      expect(field).toHaveValue(0.25);
    });
    const b = useSettingsStore.getState().backtests;
    act(() => {
      useSettingsStore.getState().set({ backtests: { ...b, crypto_cost_pct: 0.4 } });
    });
    expect(useStrategyStore.getState().settings.cost_pct).toBe(0.25);
    useChartStore.setState({ symbol: 'AAPL' });
    await waitFor(() => {
      expect(field).toHaveValue(0.05);
    });
  });

  it('a form with a typed capital keeps its commission when the tab opens again', async () => {
    stubApi({
      '/api/strategy-profiles': { body: PROFILES },
      '/api/symbols': { body: SYMBOLS },
    });
    const first = renderTab();
    await waitFor(() => {
      expect(useStrategyStore.getState().costCoin).toBe(false);
    });
    first.unmount();
    useStrategyStore.setState({ settingsTyped: true });
    const b = useSettingsStore.getState().backtests;
    useSettingsStore.getState().set({ backtests: { ...b, cost_pct: 0.1 } });
    renderTab();
    expect(await screen.findByLabelText('Commission % a fill')).toHaveValue(0.05);
    await new Promise((r) => setTimeout(r, 50)); // the symbols load: still not moved
    expect(useStrategyStore.getState().settings.cost_pct).toBe(0.05);
  });

  it('a short on the s-score pays 1% a year to borrow until a cost is typed (QB-D16)', async () => {
    const user = userEvent.setup();
    const S = { indicator: 0, output: 's', ago: 0 };
    const sScore = {
      kind: 'rules',
      profile: 'position',
      indicators: [{ id: 'residual_mr' }],
      short: { entry: [[{ left: S, op: 'gt', right: { value: 1.25, ago: 0 } }]], exit: [] },
    } as unknown as Strategy; // the short side needs only its rules here
    const view = renderWithQuery(<StrategyBacktest strategy={sScore} />);
    await user.click(screen.getByText('More costs'));
    const borrow = screen.getByRole('spinbutton', { name: 'Short borrow % a year' });
    await waitFor(() => {
      expect(borrow).toHaveValue(1);
    });
    view.unmount();
    renderWithQuery(<StrategyBacktest strategy={STRATEGY} />);
    await waitFor(() => {
      expect(useStrategyStore.getState().settings.borrow_pct).toBe(0);
    });
  });
  it('parses the response', () => {
    const r = parseBacktest(BODY);
    expect(r.strategy.cagr).toBe(0.084);
    expect(r.hindsight).toEqual({ netProfit: 90000, cagr: 0.12 });
    expect(r.decisions.scores).toEqual({ reverse: 0.1, close: -0.001, hold: 0.05 });
    expect(() => parseBacktest({ ...BODY, decisions: null })).toThrow();
  });

  it('runs the strategy against buy-and-hold, with its costs', async () => {
    const user = userEvent.setup();
    renderTab();
    const cost = screen.getByRole('spinbutton', { name: 'Commission % a fill' });
    await user.clear(cost);
    await user.type(cost, '0.1{Enter}');
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    const table = await screen.findByRole('table', { name: 'Performance' });
    // The tab says it is done, with no number of its own.
    expect(screen.getByText(/Done: its numbers are in the results/)).toBeInTheDocument();
    const row = (name: string) => within(table).getByRole('row', { name: new RegExp(name) });
    expect(row('Net profit')).toHaveTextContent('52,000');
    expect(row('Net profit')).toHaveTextContent('120,000');
    expect(row('Net annual return')).toHaveTextContent('8.40%');
    expect(row('Max drawdown')).toHaveTextContent('−21.00%');
    expect(row('Sharpe')).toHaveTextContent('0.90');
    expect(row('Win rate')).toHaveTextContent('—');
    expect(screen.getByText(/Hindsight ceiling/)).toHaveTextContent('12.00%');
    expect(screen.getByText(/opposite entries/)).toHaveTextContent(
      '7 opposite entries in a position (reversed 4, closed 1, held 2)',
    );
    expect(screen.getByText(/After an opposite entry/)).toHaveTextContent(
      'over 20 bars, a year: reverse 10.00%, close −0.10%, hold 5.00%',
    );
    expect(screen.getByText(/entries over the cap/)).toHaveTextContent(
      '2 entries over the cap of 10 a month',
    );
    // The run says which bars it traded and where they came from (A4b).
    expect(screen.getByText(/a fill, each trade/)).toHaveTextContent(
      'Over 5,000 1D bars from 27/11/2006 to 27/11/2026 (Yahoo),',
    );
    // Editing the cost without running again leaves the note on the cost of the run shown.
    await user.clear(cost);
    await user.type(cost, '0.5{Enter}');
    expect(screen.getByText(/a fill, each trade/)).toHaveTextContent('0.1% a fill');
    expect(posted).toEqual([
      {
        symbol: 'AAPL',
        interval: '1D',
        strategy: STRATEGY,
        // BT1: Settings' rate, paid on idle cash.
        settings: { ...withCalc(DEFAULT_COSTS), capital: 100000, cost_pct: 0.1 },
        start: null,
        until: null,
      },
    ]);
    // C1: a first date (Claude's run, or typed) goes with the next run.
    await user.type(screen.getByLabelText('From'), '02012015');
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    await waitFor(() => {
      expect(posted).toHaveLength(2);
    });
    expect(posted[1]).toMatchObject({ start: '2015-01-02', until: null });
    // B3: the costs under "More costs" go with the next run.
    await user.click(screen.getByText('More costs'));
    const borrow = screen.getByRole('spinbutton', { name: 'Short borrow % a year' });
    await user.clear(borrow);
    await user.type(borrow, '2{Enter}');
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    await waitFor(() => {
      expect(posted).toHaveLength(3);
    });
    expect(posted[2]).toMatchObject({ settings: { borrow_pct: 2, cost_pct: 0.5 } });
    // B2: the run opens the results panel; the trades on the chart are toggled here.
    expect(useStrategyStore.getState().resultsOpen).toBe(true);
    expect(useStrategyStore.getState().run?.query).toMatchObject({ start: '2015-01-02' });
    await user.click(screen.getByRole('button', { name: 'Hide trades on the chart' }));
    expect(useStrategyStore.getState().showTrades).toBe(false);
    useStrategyStore.setState({ resultsOpen: false });
    await user.click(await screen.findByRole('button', { name: 'Open the results' }));
    expect(useStrategyStore.getState().resultsOpen).toBe(true);
  });
  it('asks for the measured spread and says what the fills paid of it', async () => {
    const user = userEvent.setup();
    const spread = { column: 'quoted', sessions: 20, as_of: '2026-11-27' };
    let applied: typeof spread | null = spread;
    stubApi({
      '/api/strategy-profiles': { body: PROFILES },
      '/api/backtest': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse({ ...BODY, interval: '5m', spread: applied });
      },
    });
    renderTab();
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    expect(await screen.findByText(/Each fill also paid half/)).toHaveTextContent(
      "half the measured quoted bid-ask spread of its time of day, scaled to its year (AAPL's table of 20 sessions to 27/11/2026)",
    );
    expect(posted[0]).toMatchObject({ settings: { spread: 'quoted' } }); // a new run's default

    // Asked for, but the symbol's table is not sampled yet: said, not passed over.
    applied = null;
    await user.click(screen.getByText('More costs'));
    await user.selectOptions(screen.getByLabelText('Measured spread'), 'paid');
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    expect(await screen.findByText(/No measured spread was charged/)).toHaveTextContent(
      "AAPL's spread table is not sampled yet",
    );
    expect(posted[1]).toMatchObject({ settings: { spread: 'paid' } });

    // Off: nothing is said about it.
    await user.selectOptions(screen.getByLabelText('Measured spread'), 'off');
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    await waitFor(() => {
      expect(posted).toHaveLength(3);
    });
    await waitFor(() => {
      expect(screen.queryByText(/measured spread was charged/)).not.toBeInTheDocument();
    });
  });

  it('asks for the auction fills and says which fills missed their auction', async () => {
    const user = userEvent.setup();
    const note =
      "3 fills at a session's open or close took the bar's own price for want of its auction: 3 before 2016, where Alpaca's auctions begin";
    stubApi({
      '/api/strategy-profiles': { body: PROFILES },
      '/api/backtest': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse({ ...BODY, auction_note: posted.length > 1 ? note : null });
      },
    });
    renderTab();
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({ settings: { auction_fills: false } }); // off by default
    expect(screen.queryByText(/Auction fills:/)).not.toBeInTheDocument();

    await user.click(screen.getByText('More costs'));
    await user.click(screen.getByRole('checkbox', { name: 'Auction fills' }));
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    expect(await screen.findByText(/Auction fills:/)).toHaveTextContent(`Auction fills: ${note}.`);
    expect(posted[1]).toMatchObject({ settings: { auction_fills: true } });
    expect(screen.getByText(/official auctions, each trade/)).toHaveTextContent(
      "0.05% a fill, a session's open and close at its official auctions, each trade",
    );
  });

  it('says which fills a trading halt moved', async () => {
    const user = userEvent.setup();
    const note =
      '1 fill moved by a trading halt to the first price after it (none fills during one)';
    stubApi({
      '/api/strategy-profiles': { body: PROFILES },
      '/api/backtest': { body: { ...BODY, halt_note: note } },
    });
    renderTab();
    await user.click(screen.getByRole('button', { name: 'Run backtest' }));
    expect(await screen.findByText(/Trading halts:/)).toHaveTextContent(`Trading halts: ${note}.`);
  });
});
