import { sourceLabel } from '../api/bars.ts';
import type { CostSettings } from '../api/backtest.ts';
import type { Schemas } from '../api/client.ts';
import type { Condition, Operand, RulesStrategy, Strategy } from '../api/strategies.ts';
import { MONTHS, WEEKDAYS } from './ruleDraft.ts';
import { datesIn } from './calendar.ts';
import { amountsHidden, HIDDEN } from './formatNumber.ts';
import { symbolName } from './symbolName.ts';

/** Readable rules for the Strategy tab (P4 B0); the rule builder arrives in B2. */

const OPS: Record<Condition['op'], string> = {
  lt: '<',
  gt: '>',
  crosses_above: 'crosses above',
  crosses_below: 'crosses below',
  eq: '=',
  in: 'is one of',
};

type Indicators = NonNullable<RulesStrategy['indicators']>;

export function operandText(op: Operand, indicators: Indicators): string {
  const ago = op.ago > 0 ? ` ${String(op.ago)} bars ago` : '';
  if (op.value !== null && op.value !== undefined) return String(op.value);
  if (op.price !== null && op.price !== undefined) return `${op.price}${ago}`;
  const ind = indicators[op.indicator ?? -1];
  if (ind === undefined) return '?';
  const params = Object.values(ind.params ?? {}).join(', ');
  const name = `${ind.id.toUpperCase()}${params === '' ? '' : `(${params})`}`;
  const output = op.output === ind.id || op.output === 'ma' ? '' : ` ${op.output ?? ''}`;
  const interval = ind.interval === null || ind.interval === undefined ? '' : ` ${ind.interval}`;
  return `${name}${output}${interval}${ago}`;
}

export function conditionText(c: Condition, indicators: Indicators): string {
  const left = operandText(c.left, indicators);
  const ind = indicators[c.left.indicator ?? -1];
  const names =
    ind?.id === 'calendar' && c.left.output === 'weekday'
      ? WEEKDAYS
      : ind?.id === 'calendar' && c.left.output === 'month'
        ? MONTHS
        : null;
  const word = (v: number) => names?.[v - 1] ?? String(v);
  if (c.right.values !== null && c.right.values !== undefined) {
    return `${left} ${OPS[c.op]} {${c.right.values.map(word).join(', ')}}`;
  }
  const right =
    c.right.value !== null && c.right.value !== undefined
      ? word(c.right.value)
      : operandText(c.right, indicators);
  return `${left} ${OPS[c.op]} ${right}`;
}

/** One line per group (its conditions ANDed); the groups are ORed. */
export function groupsText(groups: readonly Condition[][], indicators: Indicators): string[] {
  return groups.map((g) => g.map((c) => conditionText(c, indicators)).join(' and '));
}

type Exits = NonNullable<RulesStrategy['exits']>;

function levelText(level: NonNullable<Exits['stop']>, atrLength: number): string {
  return level.kind === 'percent'
    ? `${String(level.value)}%`
    : `${String(level.value)} × ATR(${String(atrLength)})`;
}

/** The exits as the engine (B1) will run them. */
export function exitsText(exits: Exits | undefined): string[] {
  const e: Partial<Exits> = exits ?? {};
  const atr = e.atr_length ?? 14;
  return [
    ...((e.on_opposite ?? true) ? ['on the other side’s entry'] : []),
    ...(e.stop ? [`stop ${levelText(e.stop, atr)}`] : []),
    ...(e.target ? [`target ${levelText(e.target, atr)}`] : []),
    ...(e.trailing ? [`trailing stop ${levelText(e.trailing, atr)}`] : []),
    ...(e.time_stop_bars ? [`after ${String(e.time_stop_bars)} bars`] : []),
  ];
}

type Entry = NonNullable<RulesStrategy['entry']>;

const ENTRY_KINDS: Record<Entry['kind'], string> = {
  market: 'a market order at the next open',
  limit: 'a limit order',
  stop: 'a stop order',
  stop_limit: 'a stop-limit order',
  limit_on_open: 'a limit order in the opening auction',
  limit_on_close: 'a limit order in the closing auction',
};

/** How an entry is ordered (AG1a): read-only, null for the default (a market order). */
export function entryText(entry: Entry | undefined, atrLength = 14): string | null {
  if (entry === undefined || entry.kind === 'market') return null;
  const base = entry.long_at || entry.short_at ? 'the price chosen' : 'the signal bar’s close';
  const offset = entry.offset ? `, ${levelText(entry.offset, atrLength)} away from ${base}` : '';
  const limit = entry.limit ? `, its limit ${levelText(entry.limit, atrLength)} beyond` : '';
  const valid = {
    day: 'for the day',
    bars: `for ${String(entry.bars ?? 1)} bars`,
    gtc: 'until cancelled',
  }[entry.time_in_force];
  return `${ENTRY_KINDS[entry.kind]}${offset}${limit}, valid ${valid}`;
}

/** The scale-out and break-even of the exits (AG1a), when set. */
export function exitPlanText(exits: Exits | undefined): string[] {
  const e: Partial<Exits> = exits ?? {};
  const atr = e.atr_length ?? 14;
  return [
    ...(e.second_target
      ? [
          `closes ${String(e.first_share ?? 50)}% at the target and the rest at ${levelText(e.second_target, atr)}`,
        ]
      : []),
    ...(e.break_even ? [`moves the stop to the entry after ${levelText(e.break_even, atr)}`] : []),
  ];
}

type Sizing = NonNullable<Strategy['sizing']>;

/** An amount as it was typed, or hidden (QW5). */
const typed = (v: number) => (amountsHidden() ? HIDDEN : String(v));

/** How much each entry trades (B3): "all of the equity" by default. */
export function sizingText(sizing: Sizing | undefined): string {
  const s: Partial<Sizing> = sizing ?? {};
  const v = s.value ?? 100;
  const size = {
    equity: v === 100 ? 'all of the equity' : `${String(v)}% of the equity`,
    units: `${typed(v)} units`,
    money: `${typed(v)} in the symbol's currency`,
    risk: `the size that loses ${String(v)}% of the equity at the stop`,
    volatility: `a size for ${String(v)}% volatility a year (the ${s.forecast === 'har_rv' ? 'HAR-RV forecast from the 5m bars' : 'HAR forecast'})`,
  }[s.kind ?? 'equity'];
  return s.var_cap
    ? `${size}, its one-bar 99% VaR at most ${String(s.var_cap)}% of the equity`
    : size;
}

/** The costs of a run: the commission and every other one that is set (B3). */
export function costsText(s: CostSettings): string {
  const parts = [
    `${String(s.cost_pct)}% a fill`,
    ...(s.slippage_bps ? [`${String(s.slippage_bps)} bps slippage`] : []),
    ...(s.slippage_range_pct ? [`${String(s.slippage_range_pct)}% of a bar's range slippage`] : []),
    ...(s.per_unit ? [`${String(s.per_unit)} a unit`] : []),
    ...(s.per_fill ? [`${String(s.per_fill)} a fill`] : []),
    ...(s.borrow_pct ? [`${String(s.borrow_pct)}% a year to borrow`] : []),
    ...(s.auction_fills ? ["a session's open and close at its official auctions"] : []),
  ];
  return parts.join(', ');
}

/**
 * What a run's fills paid of the measured spread (A4b): `asked` is the cost setting, `applied`
 * what the backend charged. Empty when nothing was asked or the bars are daily.
 */
export function spreadText(
  asked: CostSettings['spread'],
  applied: Schemas['SpreadApplied'] | null,
  symbol: string,
  intraday: boolean,
): string {
  if (applied !== null) {
    const what = applied.column === 'quoted' ? 'quoted bid-ask spread' : 'spread trades paid';
    return (
      `Each fill also paid half the measured ${what} of its time of day, scaled to its year ` +
      `(${symbolName(symbol)}'s table of ${String(applied.sessions)} sessions to ${datesIn(applied.as_of)}).`
    );
  }
  if (asked === 'off' || !intraday) return '';
  return (
    `No measured spread was charged: ${symbolName(symbol)}'s spread table is not sampled yet. Where Alpaca ` +
    'serves its quotes the sampling has started (about 25 minutes); run again then.'
  );
}

/**
 * " from 2016-01-04 to 2026-11-27 (Alpaca SIP)": the span of the bars a run traded (`time`, as
 * `/api/bars` gives it) and where they came from (A4b). Older history is the user's to download.
 */
export function barsText(
  time: readonly (string | number)[],
  source: string,
  type?: string,
): string {
  const day = (t: string | number) =>
    typeof t === 'string' ? t : new Date(t * 1000).toISOString().slice(0, 10);
  const first = time[0];
  const last = time.at(-1);
  const span =
    first === undefined || last === undefined
      ? ''
      : ` from ${datesIn(day(first))} to ${datesIn(day(last))}`;
  return source === '' ? span : `${span} (${sourceLabel(source, type)})`;
}
