import type {
  Board,
  BoardCondition,
  BoardPrice,
  BoardState,
  MachineStands,
  TelegramState,
  WatchRow,
} from '../api/board.ts';
import type { CsvTable } from '../components/csv.ts';
import { format, plural } from '../components/formatNumber.ts';
import { ageText } from '../components/sizingView.ts';
import { symbolName } from '../components/symbolName.ts';

/**
 * The Watch board's view (NT6, ADR 0169; LK8, ADR 0219), pure: each column's text, the condition
 * that blocks a row, the sort (closest to firing first, or by any column), the filters and the CSV.
 * Numbers go through `format` and `plural`; a price shows its symbol's tick.
 */

export const COLUMNS = [
  ['watcher', 'Watcher'],
  ['symbol', 'Symbol'],
  ['state', 'State'],
  ['conditions', 'Conditions'],
  ['blocking', 'Blocking'],
  ['distance', 'Distance'],
  ['price', 'Last price'],
  ['feed', 'Feed'],
  ['checked', 'Last check'],
  ['next', 'Next check'],
  ['telegram', 'Telegram'],
] as const;
export type Column = (typeof COLUMNS)[number][0];
/** Closest to firing (the default), or a column. */
export type SortKey = 'closest' | Column;

export const STATES: readonly (readonly [BoardState, string])[] = [
  ['met', 'Met'],
  ['not_met', 'Not met'],
  ['fired', 'Fired'],
  ['cooling', 'Cooling down'],
  ['paused', 'Paused'],
  ['no_data', 'No data'],
];
const STATE_LABEL = Object.fromEntries(STATES) as Record<BoardState, string>;

const FEED_LABEL: Record<BoardPrice['feed'], string> = {
  live: 'Live',
  polled: 'Polled',
  delayed: 'Delayed',
  nightly: 'Nightly',
};

const TELEGRAM_LABEL: Record<string, string> = {
  ok: 'OK',
  quiet: 'Quiet hours',
  error: 'Error',
  off: 'Off',
  not_set_up: 'Not set up',
  offline: 'Offline',
};

/** Where a state machine stands (LK14): its state and the bars before the state's time limit. */
export function machineText(m: MachineStands): string {
  if (m.state === null) return 'Not known yet';
  return m.left == null ? m.state : `${m.state} (${plural(m.left, 'bar')} left)`;
}

export function stateText(r: WatchRow): string {
  if (r.machine != null) {
    const at = machineText(r.machine);
    return r.state === 'met' || r.state === 'not_met' ? at : `${STATE_LABEL[r.state]} · ${at}`;
  }
  const left = r.state === 'cooling' && r.cool > 0 ? ` (${plural(r.cool, 'bar')} left)` : '';
  const parts = [STATE_LABEL[r.state] + left];
  if (r.hold_in != null) parts.push(`true now, held after ${plural(r.hold_in, 'more bar')}`);
  if (r.rearm_in != null) parts.push(`re-arms after ${plural(r.rearm_in, 'more false bar')}`);
  if (r.warming) parts.push('warming up');
  return parts.join(' · ');
}

/** N of M rows, and the conditions still needed when they are not the rows that miss. */
export function conditionsText(r: WatchRow): string {
  if (r.strategy) return 'Strategy';
  if (r.met == null || r.total == null) return '—';
  const needs =
    r.needed == null || r.needed === 0 || r.needed === r.total - r.met
      ? ''
      : ` · needs ${format(r.needed, 'count')} more`;
  return `${format(r.met, 'count')} of ${format(r.total, 'count')}${needs}`;
}

const priceOpts = (r: WatchRow, c: BoardCondition) =>
  c.kind === 'price' && r.decimals != null ? { decimals: r.decimals } : {};

/** One side of a condition, in its own kind. */
export const sideText = (r: WatchRow, c: BoardCondition, side: 'left' | 'right'): string =>
  (side === 'left' ? c.value_text : null) ?? format(c[side], c.kind, priceOpts(r, c));

/** A condition's distance in its own units, in its typical one-bar moves (σ) and, for prices, in
 *  ATR; or its note (a sequence's progress). */
export function distanceText(r: WatchRow, c: BoardCondition): string {
  if (c.note != null) return c.note;
  if (c.gap == null) return '—';
  const parts = [format(c.gap, c.kind, priceOpts(r, c))];
  if (c.sigma != null) parts.push(`${format(c.sigma, 'number')}σ`);
  if (c.atr != null) parts.push(`${format(c.atr, 'number')} ATR`);
  return parts.join(' · ');
}

/** The condition that blocks the row's firing. One that holds blocks inside a `not` or with a
 *  negative weight: its distance is what is left until it stops holding, so its sign turns. */
export function blocking(r: WatchRow): BoardCondition | null {
  const c = r.deciding == null ? undefined : r.conditions?.[r.deciding];
  if (c === undefined) return null;
  if (c.met !== true) return c;
  const back = (x: number | null | undefined) => (x == null ? null : -x);
  return {
    ...c,
    label: `not ${c.label}`,
    gap: back(c.gap),
    sigma: back(c.sigma),
    pct: back(c.pct),
    atr: back(c.atr),
  };
}

/** The blocking condition with its value (a price is in its own column), or why there is none. */
export function blockingText(r: WatchRow): string {
  if (r.needed === 0)
    return r.hold_in == null ? 'None: the rule holds' : `Held for ${plural(r.hold_in, 'more bar')}`;
  const c = blocking(r);
  if (c !== null)
    return c.kind === 'price' || (c.left == null && c.value_text == null)
      ? c.label
      : `${c.label} (${sideText(r, c, 'left')})`;
  if (r.needed != null) return 'No single condition';
  return (r.groups ?? []).length > 0 ? 'It can never hold' : '—';
}

/** The newest price: a live tick when the board has one, else the last closed bar's close. */
export function lastPrice(
  r: WatchRow,
  prices: Board['prices'],
): { price: number | null; time: number | null; feed: BoardPrice['feed'] | null } {
  const p = prices[r.symbol];
  if (p?.price != null) return { price: p.price, time: p.time ?? null, feed: p.feed };
  return {
    price: r.close ?? null,
    time: r.closed_at ?? null,
    feed: p?.feed ?? (r.research ? 'nightly' : null),
  };
}

export function priceText(r: WatchRow, prices: Board['prices'], now: number): string {
  const p = lastPrice(r, prices);
  if (p.price === null) return '—';
  const price = format(p.price, 'price', r.decimals == null ? {} : { decimals: r.decimals });
  return p.time === null ? price : `${price} · ${ageText(Math.max(0, now - p.time))}`;
}

export function feedText(r: WatchRow, prices: Board['prices']): string {
  const feed = lastPrice(r, prices).feed;
  return feed === null ? '—' : FEED_LABEL[feed];
}

export function telegramText(r: WatchRow, t: TelegramState | null): string {
  if (!r.telegram) return 'Not on for this watcher';
  if (r.muted) return 'Muted';
  if (t === null) return '—';
  if (t.capped) return 'Daily cap reached';
  return TELEGRAM_LABEL[t.state] ?? t.state;
}

/** Closest to firing (LK8's answer): the fewest conditions still needed first, then the blocking
 *  one's distance in σ (none after the rest); no data and paused rows last. A rule that holds has
 *  only its hold left. */
function closest(r: WatchRow): [number, number, number] {
  if (r.state === 'no_data' || r.state === 'paused') return [1, 0, 0];
  if (r.needed === 0) return [0, 0, r.hold_in ?? 0];
  return [0, r.needed ?? Infinity, blocking(r)?.sigma ?? Infinity];
}

type Value = string | number | null;

function valueOf(r: WatchRow, key: Column, board: Board): Value {
  switch (key) {
    case 'watcher':
      return r.title;
    case 'symbol':
      return symbolName(r.symbol);
    case 'state':
      return STATE_LABEL[r.state];
    case 'conditions':
      return r.met ?? null;
    case 'blocking':
      return blockingText(r);
    case 'distance':
      return blocking(r)?.sigma ?? null;
    case 'price':
      return lastPrice(r, board.prices).price;
    case 'feed':
      return feedText(r, board.prices);
    case 'checked':
      return r.checked_at ?? null;
    case 'next':
      return r.next_check ?? null;
    case 'telegram':
      return telegramText(r, board.telegram);
  }
}

/** The rows in `key`'s order (`up`: ascending); an empty value last either way. */
export function sortRows(rows: readonly WatchRow[], key: SortKey, up: boolean, board: Board) {
  const sign = up ? 1 : -1;
  return [...rows].sort((a, b) => {
    if (key === 'closest') {
      const [x, y] = [closest(a), closest(b)];
      const by = (i: number) => (x[i] === y[i] ? 0 : (x[i] ?? 0) < (y[i] ?? 0) ? -1 : 1);
      return by(0) || sign * (by(1) || by(2)) || a.key.localeCompare(b.key);
    }
    const x = valueOf(a, key, board);
    const y = valueOf(b, key, board);
    if (x === null) return y === null ? 0 : 1;
    if (y === null) return -1;
    const order =
      typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y));
    return sign * order || a.key.localeCompare(b.key);
  });
}

export interface Filters {
  /** An alert id, or '' for every watcher. */
  watcher: string;
  /** A state, or '' for every state. */
  state: BoardState | '';
}

export const filterRows = (rows: readonly WatchRow[], f: Filters): WatchRow[] =>
  rows.filter(
    (r) =>
      (f.watcher === '' || r.alert_id === f.watcher) && (f.state === '' || r.state === f.state),
  );

/** The board as a file, in the order shown, every column (numbers in full). */
export function boardTable(rows: readonly WatchRow[], board: Board): CsvTable {
  return {
    headers: [
      'Watcher',
      'Symbol',
      'Interval',
      'State',
      'Conditions met',
      'Conditions',
      'Conditions needed',
      'Blocking',
      'Distance',
      'Distance σ',
      'Distance ATR',
      'Distance %',
      'Last price',
      'Price time (UTC)',
      'Feed',
      'Last check (UTC)',
      'Next check (UTC)',
      'Telegram',
      'Paused',
      'Muted',
      'Reason',
    ],
    rows: rows.map((r) => {
      const p = lastPrice(r, board.prices);
      const c = blocking(r);
      const iso = (t: number | null | undefined) =>
        t == null ? null : new Date(t * 1000).toISOString();
      return [
        r.title,
        r.symbol,
        r.interval,
        stateText(r),
        r.met ?? null,
        r.total ?? null,
        r.needed ?? null,
        c?.label ?? null,
        c?.gap ?? null,
        c?.sigma ?? null,
        c?.atr ?? null,
        c?.pct ?? null,
        p.price,
        iso(p.time),
        feedText(r, board.prices),
        iso(r.checked_at),
        iso(r.next_check),
        telegramText(r, board.telegram),
        r.paused,
        r.muted,
        r.reason ?? null,
      ];
    }),
  };
}
