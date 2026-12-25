/**
 * LP10's CSV files: each table as it is on screen, with English headers (the API's field names),
 * every number at full precision (never through `format`), times through `csvTime` (a day as it
 * is, a moment in ISO 8601 UTC) beside the exchange's zone, and a missing value empty.
 */
import type { AccountView } from '../api/accounts.ts';
import type { Firing } from '../api/alerts.ts';
import type { BacktestResult, BacktestTrade, DrawdownPeriod } from '../api/backtest.ts';
import type { StudyResult } from '../api/eventResearch.ts';
import type { FollowUpRecord, ShadowTrade } from '../api/followUps.ts';
import type { JournalDay, JournalEntry, JournalTag } from '../api/journal.ts';
import type { LeaderboardRow } from '../api/leaderboard.ts';
import type { TrendRow } from '../api/trendPortfolio.ts';
import { passportScore } from './passportText.ts';
import { pointText } from './trendText.ts';
import type { BoardRow, RankingSummary } from '../api/ranking.ts';
import type { ScreenResult } from '../api/screens.ts';
import type { ChartData } from '../store/chartDataStore.ts';
import { csvFileName, csvTime, downloadCsv, type CsvCell, type CsvTable } from './csv.ts';
import { valueOutputs } from './useChartIndicators.ts';

/** A symbol's exchange zone (`SymbolInfo.timezone`); null: not known. */
export type ZoneOf = (symbol: string) => string | null;

export const zonesOf =
  (symbols: readonly { symbol: string; timezone: string }[] | undefined): ZoneOf =>
  (symbol) =>
    symbols?.find((s) => s.symbol === symbol)?.timezone ?? null;

/** The named fields of each row, the names being the headers. */
function fields<T>(rows: readonly T[], keys: readonly (keyof T & string)[]): CsvTable {
  return { headers: keys, rows: rows.map((row) => keys.map((key) => row[key] as CsvCell)) };
}

const TRADE = [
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
] as const;

function trade(t: BacktestTrade): CsvCell[] {
  return TRADE.map((key) => (key.endsWith('_time') ? csvTime(t[key]) : t[key]));
}

export function backtestTrades(result: BacktestResult, zone: string | null): CsvTable {
  return {
    headers: [...TRADE, 'exchange_tz'],
    rows: result.trades.map((t) => [...trade(t), zone]),
  };
}

export function backtestEquity(result: BacktestResult, zone: string | null): CsvTable {
  return {
    headers: ['time', 'equity', 'buy_and_hold_equity', 'exchange_tz'],
    rows: result.time.map((time, i) => [
      csvTime(time),
      result.equity[i] ?? null,
      result.buyAndHoldEquity[i] ?? null,
      zone,
    ]),
  };
}

const PERIOD = [
  'start',
  'trough',
  'recovery',
  'depth',
  'trading_days_down',
  'trading_days_to_recover',
  'trading_days',
  'calendar_days_down',
  'calendar_days_to_recover',
  'calendar_days',
] as const;

/** XY1: both tables of the Risk over time tab, a `series` column naming whose period it is. */
export function backtestDrawdowns(result: BacktestResult, zone: string | null): CsvTable {
  const rows = (series: string, periods: readonly DrawdownPeriod[]) =>
    periods.map((p) => [
      series,
      ...PERIOD.map((key) =>
        key === 'start' || key === 'trough' || key === 'recovery' ? csvTime(p[key]) : p[key],
      ),
      zone,
    ]);
  return {
    headers: ['series', ...PERIOD, 'exchange_tz'],
    rows: [
      ...rows('strategy', result.drawdowns.strategy),
      ...rows('buy_and_hold', result.drawdowns.buyAndHold),
    ],
  };
}

/** The chart's loaded bars (cut at a replay's cursor, as published) with every output drawn of
 *  a visible indicator, on its bar as drawn (LP8's longer interval included). */
export function chartBars(data: ChartData, zone: string | null): CsvTable {
  const outputs = data.views
    .filter((view) => view.instance.visible && view.note === null && view.error === null)
    .flatMap((view) =>
      valueOutputs(view)
        .filter((output) => output.shown)
        .map((output) => ({ name: `${view.label} · ${output.label}`, values: output.values })),
    );
  // Two of the same indicator would share a header: the later ones are numbered.
  const seen = new Map<string, number>();
  const names = outputs.map(({ name }) => {
    const n = (seen.get(name) ?? 0) + 1;
    seen.set(name, n);
    return n === 1 ? name : `${name} #${String(n)}`;
  });
  const volume = data.hasVolume ? ['volume'] : [];
  return {
    headers: [
      'time',
      'open',
      'high',
      'low',
      'close',
      ...volume,
      ...names,
      'adjusted',
      'transform',
      'exchange_tz',
    ],
    rows: data.bars.map((bar, i) => [
      csvTime(bar.time),
      bar.open,
      bar.high,
      bar.low,
      bar.close,
      ...(data.hasVolume ? [bar.volume] : []),
      ...outputs.map(({ values }) => values[i] ?? null),
      data.series?.adjusted ?? null,
      data.series?.transform ?? null,
      zone,
    ]),
  };
}

/** Saves the chart's bars as `AAPL_1D_bars_<today>.csv` (`heikin-ashi` before `bars` when the
 *  bars are Heikin Ashi's). Returns why nothing was saved (no bars yet, a visible indicator still
 *  computing, whose column would be empty), or null. */
export function downloadChartBars(data: ChartData | null, zoneOf: ZoneOf): string | null {
  const series = data?.series;
  if (data == null || series == null || data.bars.length === 0) {
    return 'No bars to download yet: try again once the chart has loaded.';
  }
  if (data.views.some((view) => view.instance.visible && view.isFetching)) {
    return 'An indicator is still computing: try again in a moment.';
  }
  downloadCsv(
    chartBars(data, zoneOf(series.symbol)),
    csvFileName([
      series.symbol,
      series.interval,
      series.transform === 'heikin_ashi' ? 'heikin-ashi' : null,
      'bars',
    ]),
  );
  return null;
}

/** The journal's daily notes (XY4), a file of their own beside the decisions'. */
export function journalNotes(days: readonly JournalDay[]): CsvTable {
  return {
    headers: ['day', 'note', 'updated_at'],
    rows: days.map((d) => [d.day, d.text, d.updated_at]),
  };
}

/** The decision journal's entries as listed (LP3's tags by group, names joined by "; "). */
export function journalDecisions(
  entries: readonly JournalEntry[],
  tags: readonly JournalTag[],
  zoneOf: ZoneOf,
): CsvTable {
  const named = (ids: readonly number[], group: JournalTag['group']) =>
    tags
      .filter((tag) => tag.group === group && ids.includes(tag.id))
      .map((tag) => tag.name)
      .join('; ');
  return {
    headers: [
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
    ],
    rows: entries.map(({ decision: d, outcome: o, notes, void: voided, tags: ids }) => [
      csvTime(d.time),
      d.symbol,
      d.interval,
      d.side,
      d.entry,
      d.stop,
      d.target,
      d.h,
      d.entered,
      d.confidence,
      d.odds?.p ?? null,
      d.units,
      d.note,
      o?.code ?? null,
      csvTime(o?.fill_time ?? null),
      o?.fill_price ?? null,
      csvTime(o?.exit_time ?? null),
      o?.exit_price ?? null,
      o?.r ?? null,
      voided?.text ?? null,
      // One note a line (a note may hold '; '): the cell is quoted.
      notes.map((note) => note.text).join('\n'),
      named(ids, 'setup'),
      named(ids, 'mistake'),
      named(ids, 'emotion'),
      zoneOf(d.symbol),
    ]),
  };
}

/** A paper account's trades, the open ones too. */
export function accountTrades(view: AccountView, zoneOf: ZoneOf): CsvTable {
  return {
    headers: ['strategy', 'symbol', 'interval', ...TRADE, 'open', 'exchange_tz'],
    rows: view.trades.map((t) => [
      t.strategy,
      t.symbol,
      t.interval,
      ...trade(t),
      t.open,
      zoneOf(t.symbol),
    ]),
  };
}

const JOURNAL_ROW = [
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
] as const;

/** A paper account's journal: every row the agent wrote, its detail as JSON. */
export function accountJournal(view: AccountView, zoneOf: ZoneOf): CsvTable {
  return {
    headers: [...JOURNAL_ROW, 'detail', 'exchange_tz'],
    rows: view.journal.map((row) => [
      ...JOURNAL_ROW.map((key) =>
        key === 'known_at' || key === 'bar_time' ? csvTime(row[key] ?? null) : (row[key] ?? null),
      ),
      row.detail == null ? null : JSON.stringify(row.detail),
      row.symbol == null ? null : zoneOf(row.symbol),
    ]),
  };
}

export function alertsLog(log: readonly Firing[], zoneOf: ZoneOf): CsvTable {
  return {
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
    rows: log.map((f) => [
      csvTime(f.time),
      f.symbol,
      f.title,
      f.kind,
      f.price,
      csvTime(f.bar),
      f.earlier,
      csvTime(f.due),
      f.late,
      zoneOf(f.symbol),
    ]),
  };
}

const SHADOW = [
  'symbol',
  'title',
  'kind',
  'interval',
  'side',
  'state',
  'entry',
  'split',
  'stop_price',
  'target_price',
  'code',
  'exit_price',
  'gross',
  'net',
  'r_gross',
  'r_net',
  'best',
  'worst',
  'dividend',
  'benchmark',
  'bench_return',
  'hold',
  'commission',
  'slippage',
  'spread',
  'spread_pct',
  'fired_while_open',
  'decision_id',
  'note',
] as const;

/** NT4's shadow trades (prices as stored: `entry` × `split` is today's units). */
export function followUpTrades(trades: readonly ShadowTrade[], zoneOf: ZoneOf): CsvTable {
  return {
    headers: ['fired_at', 'entry_time', 'exit_time', ...SHADOW, 'exchange_tz'],
    rows: trades.map((t) => [
      csvTime(t.fired_at),
      csvTime(t.entry_time ?? null),
      csvTime(t.state === 'closed' ? (t.exit_time ?? null) : null),
      ...SHADOW.map((key) => (t[key] ?? null) as CsvCell),
      zoneOf(t.symbol),
    ]),
  };
}

/** NT4's records, an interval as its two ends. */
export function followUpRecords(records: readonly FollowUpRecord[]): CsvTable {
  const bounds = ['mean_ci', 'win_ci', 'r_ci', 'hit_ci'] as const;
  return {
    headers: [
      'title',
      'kind',
      'n',
      'live',
      'fired_while_open',
      'too_few',
      'minimum',
      'mean_net',
      'win_rate',
      'mean_r',
      'hit_rate',
      'hold',
      'random',
      'random_n',
      ...bounds.flatMap((b) => [`${b}_low`, `${b}_high`]),
      'study',
      'study_mean_net',
      'study_low',
      'study_high',
      'decayed',
    ],
    rows: records.map((r) => [
      r.title,
      r.kind,
      r.n,
      r.live,
      r.fired_while_open,
      r.too_few,
      r.minimum,
      r.mean_net ?? null,
      r.win_rate ?? null,
      r.mean_r ?? null,
      r.hit_rate ?? null,
      r.hold ?? null,
      r.random ?? null,
      r.random_n,
      ...bounds.flatMap((b) => [r[b]?.low ?? null, r[b]?.high ?? null]),
      r.research?.study ?? null,
      r.research?.mean_net ?? null,
      r.research?.low ?? null,
      r.research?.high ?? null,
      r.research?.decayed ?? null,
    ]),
  };
}

/** The screener's rows in the order shown; a column's header is its label and its key. */
export function screenRows(
  result: Pick<ScreenResult, 'columns'>,
  rows: ScreenResult['rows'],
): CsvTable {
  return {
    headers: ['symbol', 'last_bar', ...result.columns.map((c) => `${c.label} (${c.key})`)],
    rows: rows.map((row) => [
      row.symbol,
      row.time,
      ...result.columns.map((c) => row.values[c.key] ?? null),
    ]),
  };
}

export function screenLeftOut(result: ScreenResult): CsvTable {
  return fields(result.left_out, ['symbol', 'reason']);
}

/** `judged`: a run with a role (BT1): each row's account beside its symbols' medians. */
export function leaderboard(rows: readonly LeaderboardRow[], judged: boolean): CsvTable {
  const flat = rows.map((row) => ({
    ...row,
    account_return: row.account?.strategy.cagr,
    account_hold_return: row.account?.buy_and_hold.cagr,
    account_after_tax: row.account?.after_tax,
    account_hold_after_tax: row.account?.hold_after_tax,
    account_sharpe: row.account?.strategy.sharpe,
    account_hold_sharpe: row.account?.buy_and_hold.sharpe,
    account_drawdown: row.account?.strategy.max_drawdown,
    account_hold_drawdown: row.account?.buy_and_hold.max_drawdown,
    robust: passportScore(row.passport),
  }));
  return fields(flat, [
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
    ...(judged
      ? ([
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
        ] as const)
      : []),
    'note',
  ]);
}

/** The trend portfolio's three ways (BT2), each account beside holding the same assets. */
export function trendPortfolio(rows: readonly TrendRow[]): CsvTable {
  const flat = rows.map((row) => ({
    ...row,
    choice: row.model.map(pointText).join(' + '),
    return: row.account.strategy.cagr,
    hold_return: row.account.buy_and_hold.cagr,
    after_tax: row.account.after_tax,
    hold_after_tax: row.account.hold_after_tax,
    sharpe: row.account.strategy.sharpe,
    hold_sharpe: row.account.buy_and_hold.sharpe,
    drawdown: row.account.strategy.max_drawdown,
    hold_drawdown: row.account.buy_and_hold.max_drawdown,
    robust: passportScore(row.passport),
  }));
  return fields(flat, [
    'rank',
    'way',
    'choice',
    'deflated_sharpe',
    'trials',
    'passes',
    'return',
    'hold_return',
    'after_tax',
    'hold_after_tax',
    'sharpe',
    'hold_sharpe',
    'drawdown',
    'hold_drawdown',
    'invested',
    'turnover',
    'rebalances',
    'robust',
  ]);
}

export function rankingBoard(rows: readonly BoardRow[]): CsvTable {
  const flat = rows.map((row) => ({ ...row, check_passed: row.check.passed }));
  return fields(flat, [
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
}

export function rankingForward(summary: RankingSummary): CsvTable {
  return fields(summary.forward, ['as_of', 'h', 'stocks', 'board', 'universe']);
}

const HORIZON = [
  'n',
  'too_few',
  'mean_net',
  'mean_gross',
  'median_net',
  'hit_rate',
  'mfe',
  'mae',
  'baseline_n',
  'baseline_mean',
  'baseline_hit',
  'edge',
  'dates',
  'p',
  'q',
  'significant',
  'nw_t',
  'nw_p',
  'nw_n',
  'random_mean',
  'random_percentile',
] as const;
const HORIZON_BOUNDS = ['mean_ci', 'hit_ci', 'edge_ci', 'random_band'] as const;
const QUANTILES = ['q05', 'q25', 'q50', 'q75', 'q95'] as const;

/** NT5's summary: a row per variant and horizon, an interval as its two ends. */
export function eventSummary(result: StudyResult): CsvTable {
  return {
    headers: [
      'value',
      'horizon',
      ...HORIZON,
      ...QUANTILES,
      ...HORIZON_BOUNDS.flatMap((b) => [`${b}_low`, `${b}_high`]),
    ],
    rows: result.variants.flatMap((v) =>
      v.horizons.map((h) => [
        v.value,
        h.horizon,
        ...HORIZON.map((key) => (h[key] ?? null) as CsvCell),
        ...QUANTILES.map((_, i) => h.quantiles?.[i] ?? null),
        ...HORIZON_BOUNDS.flatMap((b) => [h[b]?.low ?? null, h[b]?.high ?? null]),
      ]),
    ),
  };
}

/** NT5's occurrences: the net at each horizon (empty: its window is open) and whether it counted. */
export function eventOccurrences(result: StudyResult, zoneOf: ZoneOf): CsvTable {
  const daily = result.request.interval === '1D';
  return {
    headers: [
      'symbol',
      'time',
      'value',
      'entry',
      ...result.horizons.flatMap((h) => [`net_${String(h)}`, `counted_${String(h)}`]),
      'mfe',
      'mae',
      'exchange_tz',
    ],
    rows: result.occurrences.map((o) => [
      o.symbol,
      csvTime(daily ? new Date(o.time * 1000).toISOString().slice(0, 10) : o.time),
      result.variants[o.variant]?.value ?? null,
      o.entry,
      ...result.horizons.flatMap((_, k) => [o.nets[k] ?? null, o.counted[k] ?? null]),
      o.mfe ?? null,
      o.mae ?? null,
      zoneOf(o.symbol),
    ]),
  };
}
