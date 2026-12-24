import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { withCalc } from '../api/calc.ts';
import { DEFAULT_COSTS } from '../api/backtest.ts';
import type { Strategy } from '../api/strategies.ts';
import type { ScreenQuery, WatchlistQuery } from '../api/watchlistRuns.ts';
import { calcOf, CALCULATIONS_DEFAULTS } from '../store/calcSettings.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { BacktestPanel } from './BacktestPanel.tsx';
import { StrategyWatchlist } from './StrategyWatchlist.tsx';

const STRATEGY: Strategy = { kind: 'python', profile: 'position', module: 'm', description: '' };

const metrics = (cagr: number, sharpe: number | null, trades = 4) => ({
  net_profit: cagr * 1e5,
  total_return: cagr * 3,
  cagr,
  volatility: null,
  sharpe,
  sortino: null,
  max_drawdown: -0.1,
  max_drawdown_bars: 3,
  calmar: null,
  trades,
  win_rate: 0.5,
  profit_factor: null,
  expectancy: null,
  avg_r: null,
  exposure: 0.4,
});

const row = (symbol: string, cagr: number, sharpe: number | null) => ({
  symbol,
  first: '2015-01-02',
  strategy: metrics(cagr, sharpe),
  buy_and_hold: metrics(0.08, 0.6, 1),
  trials: 3,
  deflated_sharpe: 0.4,
  note: null,
});

const portfolio = (weighting: string, end: number) => ({
  weighting,
  strategy: metrics(end / 100_000 - 1, 0.9, 12),
  buy_and_hold: metrics(0.07, 0.5, 2),
  skipped: weighting === 'equal' ? 0 : 3,
  interest: 0,
  time: ['2015-01-02', '2015-01-05'],
  equity: [100_000, end],
  buy_and_hold_equity: [100_000, 101_000],
});

const RUN = {
  interval: '1D',
  symbols: [
    row('AAPL', 0.05, 0.4),
    row('TSLA', 0.12, 0.9),
    row('^GSPC', -0.02, null),
    { symbol: 'ZZZZ', note: 'Unknown symbol' },
  ],
  portfolios: [portfolio('equal', 104_000), portfolio('risk_parity', 102_000)],
  sectors: [
    {
      sector: 'Information Technology',
      symbols: ['AAPL', 'XLK'],
      benchmark: 'XLK',
      attribution: [
        { share: 0.03, allocations: 7, skipped: 0 },
        { share: 0.015, allocations: 6, skipped: 1 },
      ],
      portfolios: [portfolio('equal', 109_000), portfolio('risk_parity', 105_000)],
    },
    {
      sector: 'Consumer Discretionary',
      symbols: ['TSLA'],
      benchmark: null,
      attribution: [
        { share: 0.02, allocations: 4, skipped: 0 },
        { share: 0.01, allocations: 4, skipped: 2 },
      ],
      portfolios: [portfolio('equal', 112_000), portfolio('risk_parity', 106_000)],
    },
    {
      sector: 'Energy',
      symbols: ['XLE'],
      benchmark: 'XLE',
      attribution: [
        { share: -0.01, allocations: 1, skipped: 0 },
        { share: -0.005, allocations: 2, skipped: 0 },
      ],
      portfolios: [],
    },
  ],
};

const SCREEN = {
  interval: '1D',
  rows: [
    {
      symbol: 'AAPL',
      time: '2026-11-27',
      long_entry: true,
      long_exit: false,
      short_entry: false,
      short_exit: true,
      last_entry: { side: 'long', bars_ago: 0 },
      regime: 'trend',
      volatility_percentile: 80,
      p_up: 0.56,
    },
    {
      symbol: 'TSLA',
      time: '2026-11-27',
      long_entry: false,
      long_exit: false,
      short_entry: false,
      short_exit: false,
      last_entry: { side: 'short', bars_ago: 7 },
      regime: 'random',
      volatility_percentile: 20,
      p_up: 0.48,
    },
    { symbol: 'ZZZZ', note: 'Unknown symbol' },
  ],
};

describe('the Watchlist section and its tabs', () => {
  beforeEach(() => {
    useChartStore.setState({ symbol: '^GSPC', interval: '1D' });
    useStrategyStore.setState({
      profile: 'position',
      current: {
        source: 'python',
        name: 'm',
        revision: 0,
        strategy: STRATEGY,
        range: { start: '2015-01-01', until: null },
      },
      settings: DEFAULT_COSTS,
      show: false,
      run: null,
      sweep: null,
      walk: null,
      luck: null,
      watchlistRun: null,
      screen: null,
      resultsOpen: false,
    });
  });

  it('runs the strategy on the open watchlist and screens it', async () => {
    stubApi({});
    const user = userEvent.setup();
    renderWithQuery(<StrategyWatchlist strategy={STRATEGY} />);
    const section = screen.getByRole('region', { name: 'Across the watchlist' });
    expect(await within(section).findByText(/^Default: 4 symbols\./)).toBeInTheDocument();
    const target = within(section).getByLabelText('Risk parity: volatility % a year');
    await user.clear(target);
    await user.type(target, '15{Enter}');
    await user.click(within(section).getByRole('button', { name: 'Run on watchlist' }));
    const s = useStrategyStore.getState();
    expect(s.resultsTab).toBe('symbols');
    expect(s.watchlistRun).toEqual({
      symbols: ['^GSPC', 'AAPL', 'TSLA', 'GBPUSD=X'],
      strategy: STRATEGY,
      interval: null,
      settings: withCalc(DEFAULT_COSTS), // BT1: Settings' rate, paid on idle cash
      start: '2015-01-01',
      until: null,
      target_volatility_pct: 15,
    });
    await user.click(within(section).getByRole('checkbox', { name: /P\(up\)/ }));
    await user.click(within(section).getByRole('button', { name: 'Screen' }));
    expect(useStrategyStore.getState().screen).toEqual({
      symbols: ['^GSPC', 'AAPL', 'TSLA', 'GBPUSD=X'],
      strategy: STRATEGY,
      interval: null,
      forecast: true,
    });
    expect(useStrategyStore.getState().resultsTab).toBe('screener');
  });

  it('says of each symbol why a HAR-RV size had no forecast', async () => {
    const unsized = (symbol: string, why: string) => ({
      ...row(symbol, 0, null),
      volatility_note: `${symbol}: ${why}`,
    });
    const run = {
      ...RUN,
      symbols: [
        row('AAPL', 0.05, 0.4),
        unsized('TEVA.TA', 'not a US stock'),
        unsized('NEW', 'too few'),
      ],
    };
    stubApi({ '/api/watchlist/run': () => jsonResponse(run) });
    const sizing = { kind: 'volatility', value: 15, var_cap: null, forecast: 'har_rv' } as const;
    useStrategyStore.getState().showWatchlistRun({
      symbols: ['AAPL', 'TEVA.TA', 'NEW'],
      strategy: { ...STRATEGY, sizing },
      interval: null,
      settings: DEFAULT_COSTS,
      start: null,
      until: null,
      target_volatility_pct: 10,
    });
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    await within(panel).findByRole('table', { name: 'Symbols' });
    expect(panel).toHaveTextContent(
      'No HAR-RV forecast to size by on 2 of 3 symbols: TEVA.TA: not a US stock; NEW: too few.',
    );
    await userEvent.setup().click(within(panel).getByRole('tab', { name: 'All symbols together' }));
    expect(panel).toHaveTextContent('at most the cash; idle cash earns nothing.');
    await userEvent.setup().click(within(panel).getByRole('radio', { name: 'Risk parity' }));
    expect(panel).toHaveTextContent('by its HAR-RV forecast');
    // BT1: a run that paid interest says so.
    act(() => {
      const query = useStrategyStore.getState().watchlistRun;
      if (query === null) throw new Error('no run');
      const settings = { ...query.settings, calc: calcOf(CALCULATIONS_DEFAULTS) };
      useStrategyStore.getState().showWatchlistRun({ ...query, settings });
    });
    await userEvent
      .setup()
      .click(await within(panel).findByRole('tab', { name: 'All symbols together' }));
    expect(await within(panel).findByText(/idle cash earns 2\.00% a year\./)).toBeInTheDocument();
  });

  it('says of each symbol which fills missed their auction or a halt moved', async () => {
    const run = {
      ...RUN,
      symbols: [
        {
          ...row('AAPL', 0.05, 0.4),
          halt_note:
            '1 fill moved by a trading halt to the first price after it (none fills during one)',
        },
        { ...row('SPY', 0.02, 0.1), auction_note: "2 fills took the bar's own price" },
      ],
    };
    stubApi({ '/api/watchlist/run': () => jsonResponse(run) });
    useStrategyStore.getState().showWatchlistRun({
      symbols: ['AAPL', 'SPY'],
      strategy: STRATEGY,
      interval: null,
      settings: { ...DEFAULT_COSTS, auction_fills: true },
      start: null,
      until: null,
      target_volatility_pct: 10,
    });
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    await within(panel).findByRole('table', { name: 'Symbols' });
    expect(panel).toHaveTextContent(
      "Auction fills on 1 of 2 symbols: SPY: 2 fills took the bar's own price.",
    );
    expect(panel).toHaveTextContent(
      'Trading halts on 1 of 2 symbols: AAPL: 1 fill moved by a trading halt to the first price after it (none fills during one).',
    );
  });

  it('sorts the symbols, switches the portfolio and filters the screener', async () => {
    stubApi({
      '/api/watchlist/run': () => jsonResponse(RUN),
      '/api/watchlist/screen': () => jsonResponse(SCREEN),
    });
    const user = userEvent.setup();
    const query: WatchlistQuery = {
      symbols: ['AAPL', 'TSLA', '^GSPC', 'ZZZZ'],
      strategy: STRATEGY,
      interval: null,
      settings: DEFAULT_COSTS,
      start: null,
      until: null,
      target_volatility_pct: 10,
    };
    useStrategyStore.getState().showWatchlistRun(query);
    renderWithQuery(<BacktestPanel />);
    const panel = screen.getByRole('region', { name: 'Results panel' });
    const table = await within(panel).findByRole('table', { name: 'Symbols' });
    const names = () =>
      within(table)
        .getAllByRole('row')
        .slice(1)
        .map((r) => r.querySelector('th')?.textContent);
    expect(names()).toEqual(['TSLA', 'AAPL', '^GSPC', 'ZZZZ']); // the best annual return first
    expect(within(table).getAllByRole('row')[4]).toHaveTextContent('ZZZZUnknown symbol');
    await user.click(within(table).getByRole('button', { name: 'Net annual' }));
    expect(names()).toEqual(['^GSPC', 'AAPL', 'TSLA', 'ZZZZ']); // the other way
    await user.click(within(table).getByRole('button', { name: 'Sharpe' }));
    expect(names()).toEqual(['TSLA', 'AAPL', '^GSPC', 'ZZZZ']); // no Sharpe: last
    expect(panel).toHaveTextContent('4 symbols · 0.05% a fill');

    await user.click(within(panel).getByRole('tab', { name: 'All symbols together' }));
    expect(within(panel).getByRole('img')).toHaveAccessibleName(/strategy ended at 104,000/);
    expect(panel).toHaveTextContent('3 symbols on one capital: each entry takes 1/3 of the equity');
    await user.click(within(panel).getByRole('radio', { name: 'Risk parity' }));
    expect(within(panel).getByRole('img')).toHaveAccessibleName(/strategy ended at 102,000/);
    expect(panel).toHaveTextContent('its share of a 10% volatility a year');
    expect(panel).toHaveTextContent('3 entries not taken');

    // E4: the same run by sector; the weighting chosen stays.
    await user.click(within(panel).getByRole('tab', { name: 'Sectors' }));
    const sectors = within(panel).getByRole('table', { name: 'Sectors' });
    const [, tech, cars, energy, all] = within(sectors).getAllByRole('row');
    expect(tech).toHaveTextContent('Information Technology21.50%65.00%−10.00%0.90XLK 7.00%');
    expect(cars).toHaveTextContent('Consumer Discretionary11.00%4');
    expect(cars).toHaveTextContent('Its symbols 7.00%');
    // Only its ETF ran: its part of the portfolio, no portfolio of its own to open.
    expect(energy).toHaveTextContent('Energy1−0.50%2———');
    expect(within(energy as HTMLElement).queryByRole('button')).toBeNull();
    expect(all).toHaveTextContent('All sectors42.00%12');
    expect(panel).toHaveTextContent("The watchlist's one portfolio made 6.00%");
    expect(within(panel).getByRole('img')).toHaveAccessibleName(/strategy ended at 105,000/);
    expect(panel).toHaveTextContent(
      'Information Technology: its 1 symbols alone on the full capital',
    );
    expect(panel).toHaveTextContent("Against buy-and-hold of XLK from the portfolio's first bar");
    await user.click(within(sectors).getByRole('button', { name: 'Consumer Discretionary' }));
    expect(within(panel).getByRole('img')).toHaveAccessibleName(/strategy ended at 106,000/);
    expect(panel).toHaveTextContent('its ETF did not run');
    await user.click(within(panel).getByRole('radio', { name: 'Equal weight' }));
    expect(within(panel).getByRole('img')).toHaveAccessibleName(/strategy ended at 112,000/);
    expect(within(sectors).getAllByRole('row')[1]).toHaveTextContent('3.00%7');

    const screenQuery: ScreenQuery = {
      symbols: query.symbols,
      strategy: STRATEGY,
      interval: null,
      forecast: true,
    };
    useStrategyStore.getState().showScreen(screenQuery);
    const screener = await within(panel).findByRole('table', { name: 'Screener' });
    expect(within(screener).getAllByRole('row')[1]).toHaveTextContent(
      'AAPL27/11/2026long entry, short exitlong, 0 bars agotrend8056.00%',
    );
    expect(panel).toHaveTextContent('2 of 2 symbols pass the filters');
    await user.selectOptions(within(panel).getByLabelText('Regime'), 'random');
    expect(panel).toHaveTextContent('1 of 2 symbols pass the filters');
    await user.selectOptions(within(panel).getByLabelText('Regime'), 'any');
    await user.click(within(panel).getByRole('checkbox', { name: 'Signals only' }));
    expect(panel).toHaveTextContent('1 of 2 symbols pass the filters');
    await user.click(within(screener).getByRole('button', { name: 'AAPL' }));
    expect(useChartStore.getState().symbol).toBe('AAPL');
    expect(useStrategyStore.getState().show).toBe(true); // the strategy's signals on the chart
  });

  it('screens again on each click, and shows an intraday bar in the display zone', async () => {
    let calls = 0;
    const intraday = {
      interval: '1h',
      rows: [{ ...SCREEN.rows[0], time: Date.UTC(2026, 10, 27, 15) / 1000 }],
    };
    stubApi({
      '/api/watchlist/screen': () => {
        calls += 1;
        return jsonResponse(intraday);
      },
    });
    const user = userEvent.setup();
    renderWithQuery(
      <>
        <StrategyWatchlist strategy={STRATEGY} />
        <BacktestPanel />
      </>,
    );
    const section = screen.getByRole('region', { name: 'Across the watchlist' });
    await within(section).findByText(/^Default: 4 symbols\./);
    await user.click(within(section).getByRole('button', { name: 'Screen' }));
    const table = await screen.findByRole('table', { name: 'Screener' });
    expect(within(table).getAllByRole('row')[1]).toHaveTextContent(/27\/11\/2026 \d\d:00/);
    expect(calls).toBe(1);
    await user.click(within(section).getByRole('button', { name: 'Screen' }));
    await waitFor(() => {
      expect(calls).toBe(2); // the same query: bars may have closed since
    });
  });
});
