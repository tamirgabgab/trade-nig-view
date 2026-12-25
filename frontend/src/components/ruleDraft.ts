import type { Interval } from '../api/bars.ts';
import type { Condition, Operand, ProfileId, RulesStrategy } from '../api/strategies.ts';

/**
 * The rule editor's draft (P4 C0): operands that name their indicator directly, so rows can be
 * edited one by one; `toStrategy` numbers the indicators the way the backend wants them.
 */

export type Price = 'open' | 'high' | 'low' | 'close';
export type Op = Condition['op'];
export type Fill = 'next_open' | 'open' | 'close';
type Params = Record<string, number | boolean | string>;

/** A price or an indicator output may be read `ago` bars back (absent = this bar). */
export type Ref =
  | { kind: 'price'; price: Price; ago?: number }
  | {
      kind: 'indicator';
      id: string;
      params: Params;
      output: string;
      interval: Interval | null;
      ago?: number;
    }
  | { kind: 'value'; value: number }
  | { kind: 'values'; values: number[] }
  /** One of the screener's fields (LP9); never a strategy's. */
  | { kind: 'field'; field: string; ago?: number }
  /** An expression (NT3): the screener's and the watchers' only, never a strategy's. */
  | { kind: 'expr'; text: string };

/** A row that is one true/false expression alone (NT3): no operator, its right side unused. */
export const IS_TRUE = 'is_true';
export type RowOp = Op | typeof IS_TRUE;

export interface Row {
  left: Ref;
  op: RowOp;
  right: Ref;
  /** The screener's and the watchers' only (LK7): a row below (above) a number that holds until
   *  the value is above (below) this one, and the row's weight in a score group. */
  until?: number | undefined;
  weight?: number;
}

/** Whether a row can hold `until` another number: it is below or above a number. */
export const canHold = (r: Row): boolean =>
  (r.op === 'lt' || r.op === 'gt') && r.right.kind === 'value' && r.left.kind !== 'value';

export interface SideDraft {
  entry: Row[][];
  exit: Row[][];
  entryFill: Fill;
  exitFill: Fill;
}

const CALENDAR = 'calendar';

/** A side with no rules. */
export const emptySide = (): SideDraft => ({
  entry: [],
  exit: [],
  entryFill: 'next_open',
  exitFill: 'next_open',
});

/** A new row: close above its 20-bar SMA. */
export const newRow = (): Row => ({
  left: { kind: 'price', price: 'close' },
  op: 'gt',
  right: { kind: 'indicator', id: 'sma', params: { length: 20 }, output: 'ma', interval: null },
});

type Indicators = NonNullable<RulesStrategy['indicators']>;

function refOf(op: Operand, indicators: Indicators): Ref {
  if (op.values !== null && op.values !== undefined) return { kind: 'values', values: op.values };
  if (op.value !== null && op.value !== undefined) return { kind: 'value', value: op.value };
  const ago = op.ago > 0 ? { ago: op.ago } : {};
  if (op.price !== null && op.price !== undefined)
    return { kind: 'price', price: op.price, ...ago };
  const ind = indicators[op.indicator ?? -1];
  return {
    kind: 'indicator',
    id: ind?.id ?? 'sma',
    params: ind?.params ?? {},
    output: op.output ?? '',
    interval: ind?.interval ?? null,
    ...ago,
  };
}

const rowsOf = (groups: Condition[][] | undefined, indicators: Indicators): Row[][] =>
  (groups ?? []).map((g) =>
    g.map((c) => ({
      left: refOf(c.left, indicators),
      op: c.op,
      right: refOf(c.right, indicators),
    })),
  );

/** The draft of a rules strategy (to edit an example or a saved one). */
export function fromStrategy(s: RulesStrategy): {
  long: SideDraft;
  short: SideDraft;
  filters: Row[][];
} {
  const ind = s.indicators ?? [];
  const side = (r: RulesStrategy['long']): SideDraft => ({
    entry: rowsOf(r?.entry, ind),
    exit: rowsOf(r?.exit, ind),
    entryFill: r?.entry_fill ?? 'next_open',
    exitFill: r?.exit_fill ?? 'next_open',
  });
  return { long: side(s.long), short: side(s.short), filters: rowsOf(s.filters, ind) };
}

/** Numbers the indicators of the operands given to it, each once (the same id, params and
 *  interval), the way the backend wants them. */
export function numbering() {
  const indicators: Indicators = [];
  const keys: string[] = [];
  const operand = (ref: Ref): Operand => {
    switch (ref.kind) {
      case 'price':
        return { price: ref.price, ago: ref.ago ?? 0 };
      case 'value':
        return { value: ref.value, ago: 0 };
      case 'values':
        return { values: ref.values, ago: 0 };
      case 'field':
      case 'expr':
        throw new Error(`A ${ref.kind} is not a strategy operand`);
      case 'indicator': {
        const key = JSON.stringify([ref.id, ref.params, ref.interval]);
        let index = keys.indexOf(key);
        if (index < 0) {
          index = keys.push(key) - 1;
          indicators.push({ id: ref.id, params: ref.params, interval: ref.interval });
        }
        return { indicator: index, output: ref.output, ago: ref.ago ?? 0 };
      }
    }
  };
  return { indicators, operand };
}

/** The strategy of a draft, its indicators numbered. */
export function toStrategy(
  base: Pick<
    RulesStrategy,
    'description' | 'exits' | 'sizing' | 'max_trades' | 'entry' | 'indicators'
  > & {
    profile: ProfileId;
  },
  long: SideDraft,
  short: SideDraft,
  filters: Row[][],
): RulesStrategy {
  const { indicators, operand } = numbering();
  const groups = (rows: Row[][]): Condition[][] =>
    rows
      .filter((g) => g.length > 0)
      .map((g) =>
        g.map((r) => {
          if (r.op === IS_TRUE) throw new Error('A true/false row is not a strategy rule');
          return { left: operand(r.left), op: r.op, right: operand(r.right) };
        }),
      );
  const side = (d: SideDraft): NonNullable<RulesStrategy['long']> => ({
    entry: groups(d.entry),
    exit: groups(d.exit),
    entry_fill: d.entryFill,
    exit_fill: d.exitFill,
  });
  const sides = { long: side(long), short: side(short) };
  // The entry order's bases (AG1a) name `base`'s indicators: renumbered with the rules'.
  const at = (op: Operand | null | undefined) =>
    op ? operand(refOf(op, base.indicators ?? [])) : null;
  const entry = base.entry && {
    ...base.entry,
    long_at: at(base.entry.long_at),
    short_at: at(base.entry.short_at),
  };
  return {
    kind: 'rules',
    profile: base.profile,
    description: base.description,
    ...(entry ? { entry } : {}),
    ...(base.exits === undefined ? {} : { exits: base.exits }),
    ...(base.sizing === undefined ? {} : { sizing: base.sizing }),
    max_trades: base.max_trades ?? null,
    indicators,
    ...sides,
    filters: groups(filters),
  };
}

const onCalendar = (ref: Ref) =>
  ref.kind === 'value' ||
  ref.kind === 'values' ||
  (ref.kind === 'indicator' && ref.id === CALENDAR);

/** Rules known before the bar starts (the calendar and numbers only): they may fill on it. */
export const calendarOnly = (groups: Row[][]) =>
  groups.every((g) => g.every((r) => onCalendar(r.left) && onCalendar(r.right)));

export const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
export const MONTHS = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

/** Names for the calendar's weekday and month (1-based), or null for other outputs. */
export function namesOf(ref: Ref): string[] | null {
  if (ref.kind !== 'indicator' || ref.id !== CALENDAR) return null;
  if (ref.output === 'weekday') return WEEKDAYS;
  if (ref.output === 'month') return MONTHS;
  return null;
}
