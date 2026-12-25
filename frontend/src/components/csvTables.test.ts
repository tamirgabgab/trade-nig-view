import type { AccountView } from '../api/accounts.ts';
import type { Firing } from '../api/alerts.ts';
import type { BacktestResult, BacktestTrade } from '../api/backtest.ts';
import type { JournalEntry, JournalTag } from '../api/journal.ts';
import type { LeaderboardRow } from '../api/leaderboard.ts';
import type { BoardRow, RankingSummary } from '../api/ranking.ts';
import type { ScreenResult } from '../api/screens.ts';
import type { ChartData } from '../store/chartDataStore.ts';
import { captureDownloads } from '../test/downloads.ts';
import {
  accountJournal,
  accountTrades,
  alertsLog,
  backtestDrawdowns,
  backtestEquity,
  backtestTrades,
  chartBars,
  downloadChartBars,
  journalDecisions,
  leaderboard,
  rankingBoard,
  rankingForward,
  screenLeftOut,
  screenRows,
} from './csvTables.ts';
import type { IndicatorView, OutputView } from './useChartIndicators.ts';

// Only the fields a table reads: the rest of each API row does not reach the file.
// eslint-disable-next-line @typescript-eslint/no-unnecessary-type-parameters -- the type is the cast's
const as = <T>(value: object) => value as unknown as T;

const NY = 'America/New_York';
const zoneOf = (symbol: string) => (symbol === 'TEVA.TA' ? 'Asia/Jerusalem' : NY);
/** A number no rounding to the screen's 2 decimals would keep. */
const X = 123.45678901234567;

const TRADE: BacktestTrade = {
  side: 'long',
  entry_time: 1797085800,
  entry_price: X,
  exit_time: 1797089400,
  exit_price: 124.5,
  reason: 'signal',
  bars: 12,
  pnl: -1.0000000000000002,
  ret: 0.008433,
  r_multiple: null,
  mae: -0.01,
  mfe: 0.02,
};

describe('the backtest', () => {
  const result = as<BacktestResult>({
    trades: [TRADE],
    time: ['2026-12-11', '2026-12-12'],
    equity: [100000, X],
    buyAndHoldEquity: [100000, 99999.5],
  });

  it('writes the trades with their times in UTC and the zone', () => {
    expect(backtestTrades(result, NY)).toEqual({
      headers: [
        'side',
        'entry_time',
        'entry_price',
        'exit_time',
        'exit_price',
        'reason',
        'bars',
        'pnl',
        'ret',
        'r_multiple',
        'mae',
        'mfe',
        'exchange_tz',
      ],
      rows: [
        [
          'long',
          '2026-12-12T14:30:00Z',
          X,
          '2026-12-12T15:30:00Z',
          124.5,
          'signal',
          12,
          -1.0000000000000002,
          0.008433,
          null,
          -0.01,
          0.02,
          NY,
        ],
      ],
    });
  });

  it('writes both equities of each bar', () => {
    expect(backtestEquity(result, NY)).toEqual({
      headers: ['time', 'equity', 'buy_and_hold_equity', 'exchange_tz'],
      rows: [
        ['2026-12-11', 100000, 100000, NY],
        ['2026-12-12', X, 99999.5, NY],
      ],
    });
  });
});

describe('the drawdown periods (XY1)', () => {
  const period = {
    start: 1797085800,
    trough: 1797089400,
    recovery: null,
    start_index: 0,
    trough_index: 1,
    end_index: 1,
    depth: -X / 1000,
    trading_days_down: 1,
    trading_days_to_recover: null,
    trading_days: 1,
    calendar_days_down: 0,
    calendar_days_to_recover: null,
    calendar_days: 0,
  };

  it('writes both tables, each row naming its series, the depth at full precision', () => {
    const result = as<BacktestResult>({
      drawdowns: { strategy: [period], buyAndHold: [{ ...period, recovery: 1797093000 }] },
    });
    const { headers, rows } = backtestDrawdowns(result, NY);
    expect(headers[0]).toBe('series');
    expect(headers.at(-1)).toBe('exchange_tz');
    expect(rows).toEqual([
      [
        'strategy',
        '2026-12-12T14:30:00Z',
        '2026-12-12T15:30:00Z',
        null,
        -X / 1000,
        1,
        null,
        1,
        0,
        null,
        0,
        NY,
      ],
      [
        'buy_and_hold',
        '2026-12-12T14:30:00Z',
        '2026-12-12T15:30:00Z',
        '2026-12-12T16:30:00Z',
        -X / 1000,
        1,
        null,
        1,
        0,
        null,
        0,
        NY,
      ],
    ]);
  });
});

describe("the chart's bars", () => {
  const output = (name: string, values: (number | null)[], extra: Partial<OutputView> = {}) =>
    as<OutputView>({
      name,
      label: name.toUpperCase(),
      plot: 'line',
      style: {},
      shown: true,
      values,
      ...extra,
    });
  const view = (label: string, outputs: OutputView[], extra: object = {}) =>
    as<IndicatorView>({
      label,
      outputs,
      note: null,
      error: null,
      instance: { visible: true },
      ...extra,
    });
  const data: ChartData = {
    bars: [
      { time: '2026-12-11', open: 1, high: 2, low: 0.5, close: X, volume: 1000 },
      { time: '2026-12-12', open: 1.5, high: 2.5, low: 1, close: 2, volume: 2000 },
    ],
    decimals: 2,
    hasVolume: true,
    gaps: [],
    series: { symbol: 'AAPL', interval: '1D', adjusted: true, transform: 'none' },
    views: [
      view('EMA 20', [output('ema', [null, X])]),
      view('EMA 20', [output('ema', [1, 2])]),
      view('RSI 14 (1W)', [output('rsi', [55.5, null])]),
      view('BB 20', [output('upper', [3, 4]), output('lower', [0, 1], { shown: false })]),
      view('Pivots', [output('marks', [1, 0], { plot: 'markers' })]),
      view('Hidden', [output('x', [9, 9])], { instance: { visible: false } }),
      view('SMA 50 (1h)', [output('sma', [])], { note: 'Drawn on a shorter chart' }),
    ],
  };

  it('writes the bars with every output drawn, numbered when two share a header', () => {
    expect(chartBars(data, NY)).toEqual({
      headers: [
        'time',
        'open',
        'high',
        'low',
        'close',
        'volume',
        'EMA 20 · EMA',
        'EMA 20 · EMA #2',
        'RSI 14 (1W) · RSI',
        'BB 20 · UPPER',
        'adjusted',
        'transform',
        'exchange_tz',
      ],
      rows: [
        ['2026-12-11', 1, 2, 0.5, X, 1000, null, 1, 55.5, 3, true, 'none', NY],
        ['2026-12-12', 1.5, 2.5, 1, 2, 2000, X, 2, null, 4, true, 'none', NY],
      ],
    });
  });

  it("names the file by the chart's symbol and interval, Heikin Ashi's bars as such", async () => {
    const files = captureDownloads();
    expect(downloadChartBars(data, zoneOf)).toBeNull();
    const series = {
      symbol: 'TEVA.TA',
      interval: '1h',
      adjusted: false,
      transform: 'heikin_ashi',
    } as const;
    downloadChartBars({ ...data, series }, zoneOf);
    // Nothing to save, or a column still computing: no file, and why.
    expect(downloadChartBars({ ...data, bars: [] }, zoneOf)).toMatch(/^No bars to download yet/);
    expect(downloadChartBars(null, zoneOf)).toMatch(/^No bars to download yet/);
    const busy = data.views.map((v, i) => (i === 0 ? { ...v, isFetching: true } : v));
    expect(downloadChartBars({ ...data, views: busy }, zoneOf)).toMatch(/still computing/);
    files.restore();
    expect(files.names()).toEqual([
      expect.stringMatching(/^AAPL_1D_bars_\d{4}-\d{2}-\d{2}\.csv$/),
      expect.stringMatching(/^TEVA\.TA_1h_heikin-ashi_bars_\d{4}-\d{2}-\d{2}\.csv$/),
    ]);
    expect((await files.text(1)).split('\r\n')[1]?.split(',').slice(-3)).toEqual([
      'false',
      'heikin_ashi',
      'Asia/Jerusalem',
    ]);
  });

  it('leaves the volume out of a symbol with none', () => {
    const table = chartBars({ ...data, hasVolume: false, views: [] }, null);
    expect(table.headers).toEqual([
      'time',
      'open',
      'high',
      'low',
      'close',
      'adjusted',
      'transform',
      'exchange_tz',
    ]);
    expect(table.rows[0]).toEqual(['2026-12-11', 1, 2, 0.5, X, true, 'none', null]);
  });
});

describe('the decision journal', () => {
  const tags = as<JournalTag[]>([
    { id: 1, group: 'setup', name: 'Breakout' },
    { id: 2, group: 'setup', name: 'Pullback' },
    { id: 9, group: 'mistake', name: 'FOMO' },
    { id: 11, group: 'emotion', name: 'Calm' },
  ]);
  const entry = as<JournalEntry>({
    id: 'a',
    decision: {
      time: 1797085800,
      symbol: 'TEVA.TA',
      interval: '1m',
      side: 'long',
      entry: X,
      stop: 22.5,
      target: 24,
      h: 60,
      entered: true,
      confidence: 60,
      odds: { p: 0.41 },
      units: 100,
      note: 'first, "quoted"',
    },
    outcome: {
      code: 'target',
      fill_time: 1797085860,
      fill_price: 22.91,
      exit_time: 1797089400,
      exit_price: 24,
      r: 1.2195121951219512,
    },
    notes: [
      { time: 1, text: 'later' },
      { time: 2, text: 'again' },
    ],
    void: null,
    tags: [9, 2, 1],
  });

  it('writes each decision with its outcome and its tags by group', () => {
    const table = journalDecisions(
      [entry, { ...entry, outcome: null, tags: [], notes: [], void: { time: 3, text: 'typo' } }],
      tags,
      zoneOf,
    );
    expect(table.headers).toEqual([
      'time',
      'symbol',
      'interval',
      'side',
      'entry',
      'stop',
      'target',
      'h',
      'entered',
      'confidence_pct',
      'p',
      'units',
      'note',
      'outcome',
      'fill_time',
      'fill_price',
      'exit_time',
      'exit_price',
      'r',
      'void',
      'notes',
      'setup_tags',
      'mistake_tags',
      'emotion_tags',
      'exchange_tz',
    ]);
    expect(table.rows).toEqual([
      [
        '2026-12-12T14:30:00Z',
        'TEVA.TA',
        '1m',
        'long',
        X,
        22.5,
        24,
        60,
        true,
        60,
        0.41,
        100,
        'first, "quoted"',
        'target',
        '2026-12-12T14:31:00Z',
        22.91,
        '2026-12-12T15:30:00Z',
        24,
        1.2195121951219512,
        null,
        'later\nagain',
        'Breakout; Pullback',
        'FOMO',
        '',
        'Asia/Jerusalem',
      ],
      [
        '2026-12-12T14:30:00Z',
        'TEVA.TA',
        '1m',
        'long',
        X,
        22.5,
        24,
        60,
        true,
        60,
        0.41,
        100,
        'first, "quoted"',
        null,
        null,
        null,
        null,
        null,
        null,
        'typo',
        '',
        '',
        '',
        '',
        'Asia/Jerusalem',
      ],
    ]);
  });
});

describe('a paper account', () => {
  const view = as<AccountView>({
    trades: [
      {
        ...TRADE,
        entry_time: '2026-12-11',
        exit_time: '2026-12-12',
        strategy: 'MA',
        symbol: 'AAPL',
        interval: '1D',
        open: true,
      },
    ],
    journal: [
      {
        seq: 3,
        wall: '2026-12-12T21:16:00+00:00',
        kind: 'fill',
        known_at: 1797109200,
        bar_time: null,
        strategy: 'MA',
        symbol: 'AAPL',
        interval: '1D',
        source: 'yahoo',
        provisional: false,
        in_sample: null,
        action: 'buy',
        side: 1,
        reason: 'entry',
        units: 10,
        price: X,
        at: 'open',
        detail: { equity: X },
      },
      {
        seq: 4,
        wall: 'w',
        kind: 'run',
        known_at: null,
        bar_time: null,
        strategy: null,
        symbol: null,
        interval: null,
        source: null,
        provisional: false,
        in_sample: null,
        action: null,
        side: null,
        reason: null,
        units: null,
        price: null,
        at: null,
        detail: null,
      },
    ],
  });

  it('writes every trade, the open ones too', () => {
    const table = accountTrades(view, zoneOf);
    expect(table.headers).toEqual([
      'strategy',
      'symbol',
      'interval',
      'side',
      'entry_time',
      'entry_price',
      'exit_time',
      'exit_price',
      'reason',
      'bars',
      'pnl',
      'ret',
      'r_multiple',
      'mae',
      'mfe',
      'open',
      'exchange_tz',
    ]);
    expect(table.rows).toEqual([
      [
        'MA',
        'AAPL',
        '1D',
        'long',
        '2026-12-11',
        X,
        '2026-12-12',
        124.5,
        'signal',
        12,
        -1.0000000000000002,
        0.008433,
        null,
        -0.01,
        0.02,
        true,
        NY,
      ],
    ]);
  });

  it("writes the agent's journal with its detail as JSON", () => {
    const table = accountJournal(view, zoneOf);
    expect(table.headers).toEqual([
      'seq',
      'wall',
      'kind',
      'known_at',
      'bar_time',
      'strategy',
      'symbol',
      'interval',
      'source',
      'provisional',
      'in_sample',
      'action',
      'side',
      'reason',
      'units',
      'price',
      'at',
      'detail',
      'exchange_tz',
    ]);
    expect(table.rows[0]).toEqual([
      3,
      '2026-12-12T21:16:00+00:00',
      'fill',
      '2026-12-12T21:00:00Z',
      null,
      'MA',
      'AAPL',
      '1D',
      'yahoo',
      false,
      null,
      'buy',
      1,
      'entry',
      10,
      X,
      'open',
      `{"equity":${String(X)}}`,
      NY,
    ]);
    expect(table.rows[1]?.slice(-2)).toEqual([null, null]);
  });
});

describe("the alerts' log", () => {
  it('writes each firing with its times in UTC', () => {
    const log: Firing[] = [
      {
        seq: 1,
        alertId: 'a',
        symbol: 'AAPL',
        title: 'AAPL above 200',
        time: 1797085800.5,
        price: X,
        bar: '2026-12-12',
        earlier: 2,
        due: null,
        late: false,
        kind: 'price',
      },
      {
        seq: 2,
        alertId: 'b',
        symbol: 'TEVA.TA',
        title: 'Bell',
        time: 1797085800,
        price: null,
        bar: null,
        earlier: 0,
        due: 1797085800,
        late: true,
        kind: null,
      },
    ];
    expect(alertsLog(log, zoneOf)).toEqual({
      headers: [
        'time',
        'symbol',
        'title',
        'kind',
        'price',
        'bar',
        'earlier',
        'due',
        'late',
        'exchange_tz',
      ],
      rows: [
        [
          '2026-12-12T14:30:00.500Z',
          'AAPL',
          'AAPL above 200',
          'price',
          X,
          '2026-12-12',
          2,
          null,
          false,
          NY,
        ],
        [
          '2026-12-12T14:30:00Z',
          'TEVA.TA',
          'Bell',
          null,
          null,
          null,
          0,
          '2026-12-12T14:30:00Z',
          true,
          'Asia/Jerusalem',
        ],
      ],
    });
  });
});

describe('the screener', () => {
  const result = as<ScreenResult>({
    columns: [
      { key: 'price', label: 'Price', kind: 'price' },
      { key: 'regime', label: 'Regime', kind: 'label' },
      { key: '0:rsi', label: 'RSI 14 · RSI', kind: 'ratio' },
    ],
    rows: [],
    left_out: [{ symbol: 'NEW', reason: 'too young: needs 252 bars, has 40' }],
  });

  it('writes the rows in the order given, a header per column with its label and key', () => {
    const rows = [
      {
        symbol: 'MSFT',
        time: '2026-12-11',
        decimals: 2,
        values: { price: X, regime: 'bull', '0:rsi': null },
      },
      {
        symbol: 'AAPL',
        time: '2026-12-11',
        decimals: 2,
        values: { price: 1, regime: 'bear', '0:rsi': 70.25 },
      },
    ];
    expect(screenRows(result, rows)).toEqual({
      headers: ['symbol', 'last_bar', 'Price (price)', 'Regime (regime)', 'RSI 14 · RSI (0:rsi)'],
      rows: [
        ['MSFT', '2026-12-11', X, 'bull', null],
        ['AAPL', '2026-12-11', 1, 'bear', 70.25],
      ],
    });
  });

  it('writes the symbols left out with their reason', () => {
    expect(screenLeftOut(result)).toEqual({
      headers: ['symbol', 'reason'],
      rows: [['NEW', 'too young: needs 252 bars, has 40']],
    });
  });
});

describe('the leaderboard and the ranking', () => {
  it("writes the leaderboard's rows", () => {
    const row = as<LeaderboardRow>({
      rank: null,
      family: 'ma',
      side: 'long',
      name: 'MA cross',
      median_dsr: X,
      median_sharpe: 0.5,
      beat: 3,
      scored: 5,
      trades: 40,
      worst_drawdown: -0.2,
      median_return: 0.1,
      median_hold_return: 0.05,
      survives: 0,
      tested: 0,
      note: 'not ranked',
      axes: ['a'],
    });
    // BT1: a run with a role has each row's account too; none (a part of its symbols): empty.
    expect(leaderboard([row], true).headers.slice(14)).toEqual([
      'passes',
      'account_return',
      'account_hold_return',
      'account_after_tax',
      'account_hold_after_tax',
      'account_sharpe',
      'account_hold_sharpe',
      'account_drawdown',
      'account_hold_drawdown',
      'robust',
      'note',
    ]);
    expect(leaderboard([row], false)).toEqual({
      headers: [
        'rank',
        'family',
        'side',
        'name',
        'median_dsr',
        'median_sharpe',
        'beat',
        'scored',
        'trades',
        'worst_drawdown',
        'median_return',
        'median_hold_return',
        'survives',
        'tested',
        'note',
      ],
      rows: [
        [null, 'ma', 'long', 'MA cross', X, 0.5, 3, 5, 40, -0.2, 0.1, 0.05, 0, 0, 'not ranked'],
      ],
    });
  });

  it("writes the ranking's board and its forward record", () => {
    const row = as<BoardRow>({
      symbol: 'AAPL',
      name: 'Apple',
      rank: 1,
      score: X,
      entry: 100,
      stop: 95,
      target: 110,
      p: 0.4,
      p_low: 0.3,
      p_high: 0.5,
      e_r: 0.1,
      e_r_low: -0.1,
      e_r_high: 0.3,
      cost_r: 0.02,
      neither: 0.05,
      labelled: 200,
      beats_constant: null,
      why: null,
      units: 12,
      binding: 'max_loss',
      check: { passed: false },
      sources: [],
    });
    const board = rankingBoard([row]);
    expect(board.headers).toEqual([
      'symbol',
      'name',
      'rank',
      'score',
      'entry',
      'stop',
      'target',
      'p',
      'p_low',
      'p_high',
      'e_r',
      'e_r_low',
      'e_r_high',
      'cost_r',
      'neither',
      'labelled',
      'beats_constant',
      'units',
      'binding',
      'why',
      'check_passed',
    ]);
    expect(board.rows).toEqual([
      [
        'AAPL',
        'Apple',
        1,
        X,
        100,
        95,
        110,
        0.4,
        0.3,
        0.5,
        0.1,
        -0.1,
        0.3,
        0.02,
        0.05,
        200,
        null,
        12,
        'max_loss',
        null,
        false,
      ],
    ]);
    const summary = as<RankingSummary>({
      forward: [{ as_of: '2026-12-01', h: 5, stocks: 20, board: X, universe: null }],
    });
    expect(rankingForward(summary)).toEqual({
      headers: ['as_of', 'h', 'stocks', 'board', 'universe'],
      rows: [['2026-12-01', 5, 20, X, null]],
    });
  });
});
