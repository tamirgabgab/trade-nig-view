import type { Board, BoardPrice, BoardState, TelegramState, WatchRow } from '../api/board.ts';
import type { CsvTable } from '../components/csv.ts';
import { format, plural } from '../components/formatNumber.ts';
import { ageText } from '../components/sizingView.ts';

/**
 * The Watch board's view (NT6, ADR 0169), pure: each column's text, the sort (closest to firing
 * first, or by any column), the filters and the CSV. Numbers go through `format` and `plural`; a
 * price shows its symbol's tick.
 */

export const COLUMNS = [
  ['watcher', 'Watcher'],
  ['symbol', 'Symbol'],
  ['state', 'State'],
  ['conditions', 'Conditions'],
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

export function stateText(r: WatchRow): string {
  const left = r.state === 'cooling' && r.cool > 0 ? ` (${plural(r.cool, 'bar')} left)` : '';
  const parts = [STATE_LABEL[r.state] + left];
  if (r.hold_in != null) parts.push(`true now, held after ${plural(r.hold_in, 'more bar')}`);
  if (r.rearm_in != null) parts.push(`re-arms after ${plural(r.rearm_in, 'more false bar')}`);
  if (r.warming) parts.push('warming up');
  return parts.join(' · ');
}

export function conditionsText(r: WatchRow): string {
  if (r.strategy) return 'Strategy';
  if (r.met == null || r.total == null) return '—';
  return `${format(r.met, 'count')} of ${format(r.total, 'count')}`;
}

/** The distance to firing: the % (sorted by), and the ATR beside it when both sides are prices. */
export function distanceText(pct: number | null | undefined, atr: number | null | undefined) {
  if (pct == null) return '—';
  return atr == null
    ? format(pct, 'percent')
    : `${format(pct, 'percent')} · ${format(atr, 'number')} ATR`;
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

/** Closest to firing (NT_PLAN's answer): the fewest conditions missing (M − N) first, then by
 *  the distance (already past first; none after the rest); no data and paused rows last. */
function closest(r: WatchRow): [number, number, number] {
  if (r.state === 'no_data' || r.state === 'paused') return [1, 0, 0];
  const missing = r.met == null || r.total == null ? Infinity : r.total - r.met;
  return [0, missing, r.pct ?? Infinity];
}

type Value = string | number | null;

function valueOf(r: WatchRow, key: Column, board: Board): Value {
  switch (key) {
    case 'watcher':
      return r.title;
    case 'symbol':
      return r.symbol;
    case 'state':
      return STATE_LABEL[r.state];
    case 'conditions':
      return r.met ?? null;
    case 'distance':
      return r.pct ?? null;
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
      'Distance %',
      'Distance ATR',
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
      const iso = (t: number | null | undefined) =>
        t == null ? null : new Date(t * 1000).toISOString();
      return [
        r.title,
        r.symbol,
        r.interval,
        stateText(r),
        r.met ?? null,
        r.total ?? null,
        r.pct ?? null,
        r.atr ?? null,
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
