import { useState, type MouseEvent } from 'react';

/** A row that can be picked: its own id (two accounts may hold one symbol) and its chart symbol. */
export interface PickRow {
  id: string;
  symbol: string;
}

export interface RowPicks {
  has: (id: string) => boolean;
  /** The picked rows' symbols, each once, in the order shown. */
  symbols: string[];
  /** Pick the row or let it go; `range`: pick every row from the last one picked to it. */
  pick: (id: string, range?: boolean) => void;
  clear: () => void;
  /** For the row's `<tr>`: Ctrl+click picks it and Shift+click a range, on its buttons too. */
  row: (id: string) => {
    'data-picked': '' | undefined;
    onMouseDownCapture: (event: MouseEvent) => void;
    onClickCapture: (event: MouseEvent) => void;
  };
}

/** Whether a click with `event`'s keys picks a row, and not on a control that is not its symbol. */
const picks = (event: MouseEvent) =>
  (event.ctrlKey || event.metaKey || event.shiftKey) &&
  !(event.target as Element).closest('input, button:not([data-symbol-menu])');

/**
 * Rows picked in a list (WV3, ADR 0261), the same in the watchlist, the screener's result, the
 * holdings and the movers. `rows`: as shown, in their order; one that is not shown is not picked.
 * `list`: another one starts with nothing picked.
 */
export function useRowPicks(rows: readonly PickRow[], list: string): RowPicks {
  const [state, setState] = useState({ list, ids: new Set<string>(), last: '' });
  if (state.list !== list) setState({ list, ids: new Set(), last: '' });
  const picked = rows.filter((r) => state.ids.has(r.id));

  const pick = (id: string, range = false) => {
    const ids = new Set(picked.map((r) => r.id));
    const from = rows.findIndex((r) => r.id === state.last);
    const to = rows.findIndex((r) => r.id === id);
    if (range && from >= 0) {
      for (const r of rows.slice(Math.min(from, to), Math.max(from, to) + 1)) ids.add(r.id);
    } else if (!ids.delete(id)) ids.add(id);
    setState({ list, ids, last: id });
  };

  return {
    has: (id) => state.ids.has(id),
    symbols: [...new Set(picked.map((r) => r.symbol))],
    pick,
    clear: () => {
      setState({ list, ids: new Set(), last: '' });
    },
    row: (id) => ({
      'data-picked': state.ids.has(id) ? '' : undefined,
      onMouseDownCapture: (event) => {
        if (picks(event)) event.preventDefault(); // no text selected from the last click to here
      },
      onClickCapture: (event) => {
        if (!picks(event)) return;
        event.stopPropagation(); // the click does not chart it too
        pick(id, event.shiftKey);
      },
    }),
  };
}
