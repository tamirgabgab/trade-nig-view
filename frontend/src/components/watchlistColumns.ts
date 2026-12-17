import type { WatchColumn, WatchlistView, WatchSort } from '../api/watchlists.ts';
import { sortBy } from '../screener/screenValues.ts';

export type ColumnId = Exclude<WatchColumn, 'symbol'>;
type FieldKind = 'price' | 'pct' | 'ratio' | 'count' | 'volume' | 'days' | 'label';

/** A watchlist column (XY4): its short header, its name in the chooser, and a field's kind. */
export interface ColumnDef {
  id: ColumnId;
  header: string;
  name: string;
  /** A screener field's kind (GET /api/screens/fields); null: one of the quotes'. */
  kind: FieldKind | null;
}

/** Every column, in the order a list shows them: the quotes', then the screener's fields. */
export const COLUMNS: readonly ColumnDef[] = [
  { id: 'spark', header: 'Last 20 days', name: 'Last 20 days (sparkline)', kind: null },
  { id: 'last', header: 'Last', name: 'Last price', kind: null },
  { id: 'chg', header: 'Chg', name: 'Change', kind: null },
  { id: 'chg_pct', header: 'Chg%', name: 'Change %', kind: null },
  { id: 'gap_pct', header: 'Gap%', name: 'Gap %', kind: 'pct' },
  { id: 'volume', header: 'Vol', name: 'Volume', kind: 'volume' },
  { id: 'volume_ratio', header: 'RVol', name: 'Volume ÷ 20-day mean', kind: 'ratio' },
  { id: 'from_high_52w_pct', header: '52wH%', name: 'From 52w high %', kind: 'pct' },
  { id: 'from_low_52w_pct', header: '52wL%', name: 'From 52w low %', kind: 'pct' },
  { id: 'atr_pct', header: 'ATR%', name: 'ATR %', kind: 'pct' },
  { id: 'volatility_percentile', header: 'HV pct', name: 'Volatility pct.', kind: 'count' },
  { id: 'regime', header: 'Regime', name: 'Regime', kind: 'label' },
  { id: 'sector', header: 'Sector', name: 'Sector', kind: 'label' },
  { id: 'age_days', header: 'Age', name: 'Age (days)', kind: 'days' },
];

const BY_ID = new Map(COLUMNS.map((c) => [c.id, c]));
// COLUMNS lists every ColumnId (the backend's WatchColumn, its order the page's).
export const columnOf = (id: ColumnId): ColumnDef => BY_ID.get(id) as ColumnDef;

/** The screener's fields among `columns` (the ones asked of GET /api/screens/values). */
export const fieldsOf = (columns: readonly ColumnId[]): ColumnId[] =>
  columns.filter((id) => columnOf(id).kind !== null);

/** `columns` with `id` shown or hidden, in `COLUMNS`' order; a hidden sort column unsorts. */
export function toggled(view: WatchlistView, id: ColumnId): WatchlistView {
  const on = !view.columns.includes(id);
  const columns = COLUMNS.map((c) => c.id).filter((c) =>
    c === id ? on : view.columns.includes(c),
  );
  return { columns, sort: !on && view.sort?.column === id ? null : view.sort };
}

/** A header's click: up, then down, then the list's own order. */
export function nextSort(sort: WatchSort | null, column: WatchSort['column']): WatchSort | null {
  if (sort?.column !== column) return { column, descending: false };
  return sort.descending ? null : { column, descending: true };
}

/** The symbols of one section in `sort`'s order (an empty value last either way). */
export function sortedSymbols(
  symbols: readonly string[],
  sort: WatchSort | null,
  valueOf: (symbol: string, column: WatchSort['column']) => number | string | null | undefined,
): readonly string[] {
  if (sort === null) return symbols;
  return sortBy(symbols, (s) => valueOf(s, sort.column), !sort.descending);
}
