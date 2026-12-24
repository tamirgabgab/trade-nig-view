/** The sort of a table whose headers sort it (a watchlist, the portfolio's Holdings). */
export interface Sort<C extends string> {
  column: C;
  descending: boolean;
}

/** A header's click: up, then down, then the list's own order. */
export function nextSort<C extends string>(sort: Sort<C> | null, column: C): Sort<C> | null {
  if (sort?.column !== column) return { column, descending: false };
  return sort.descending ? null : { column, descending: true };
}

/** `view` with column `id` shown or hidden, in `order`; a hidden sort column unsorts. */
export function toggledColumn<C extends string, S extends string>(
  order: readonly C[],
  view: { columns: readonly C[]; sort: Sort<C | S> | null },
  id: C,
): { columns: C[]; sort: Sort<C | S> | null } {
  const on = !view.columns.includes(id);
  return {
    columns: order.filter((c) => (c === id ? on : view.columns.includes(c))),
    sort: !on && view.sort?.column === id ? null : view.sort,
  };
}
