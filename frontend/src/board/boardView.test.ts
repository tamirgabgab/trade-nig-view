import { applyChanges, EMPTY_BOARD, fromSnapshot, type Board } from '../api/board.ts';
import { boardRow, boardSnapshot } from '../test/boardBody.ts';
import {
  boardTable,
  conditionsText,
  distanceText,
  feedText,
  filterRows,
  priceText,
  sortRows,
  stateText,
  telegramText,
} from './boardView.ts';

const A = boardRow({ symbol: 'AAPL', pct: 2 });
const M = boardRow({ symbol: 'MSFT', pct: -1, state: 'met', met: 1 });
const N = boardRow({ symbol: 'NVDA', pct: null, atr: null });
const X = boardRow({ symbol: 'XOM', state: 'no_data', pct: null, reason: 'no bars' });
const P = boardRow({ symbol: 'PEP', state: 'paused', pct: 0.1 });

const board = (over: Partial<Board> = {}): Board => ({
  ...fromSnapshot(boardSnapshot([A, M, N, X, P])),
  ...over,
});

describe('the board events', () => {
  it('replaces and removes rows, merges prices and keeps Telegram unless it changed', () => {
    const b = board();
    const moved = { ...A, pct: 0.5 };
    const next = applyChanges(b, {
      seq: 4,
      rows: [moved],
      removed: [X.key],
      prices: { AAPL: { price: 99, time: 10, feed: 'live' } },
    });
    expect(next.seq).toBe(4);
    expect(next.rows[A.key]).toEqual(moved);
    expect(next.rows[X.key]).toBeUndefined();
    expect(next.prices['AAPL']?.price).toBe(99);
    expect(next.telegram).toEqual(b.telegram);
    const capped = applyChanges(next, { seq: 5, telegram: { state: 'ok', capped: true } });
    expect(capped.telegram?.capped).toBe(true);
    expect(capped.prices['AAPL']?.price).toBe(99);
  });

  it('ignores an event the board already has', () => {
    const b = board();
    expect(applyChanges(b, { seq: 3, removed: [A.key] })).toBe(b);
    expect(applyChanges(EMPTY_BOARD, { seq: 1, rows: [A] }).rows[A.key]).toEqual(A);
  });
});

describe('the board view', () => {
  it('sorts by the conditions missing, then the distance; no data and paused last', () => {
    const two = boardRow({ symbol: 'TWO', met: 0, total: 2, pct: 0.1 });
    expect(sortRows([two, A, M], 'closest', true, board()).map((r) => r.symbol)).toEqual([
      'MSFT',
      'AAPL',
      'TWO',
    ]);
  });

  it('sorts closest to firing first, rows without a distance next, no data and paused last', () => {
    expect(sortRows([A, X, N, P, M], 'closest', true, board()).map((r) => r.symbol)).toEqual([
      'MSFT',
      'AAPL',
      'NVDA',
      'PEP',
      'XOM',
    ]);
  });

  it('sorts by a column both ways, an empty value last either way', () => {
    const by = (up: boolean) => sortRows([A, M, N], 'distance', up, board()).map((r) => r.symbol);
    expect(by(true)).toEqual(['MSFT', 'AAPL', 'NVDA']);
    expect(by(false)).toEqual(['AAPL', 'MSFT', 'NVDA']);
    expect(sortRows([M, A], 'symbol', true, board()).map((r) => r.symbol)).toEqual([
      'AAPL',
      'MSFT',
    ]);
  });

  it('filters by watcher and by state', () => {
    const other = boardRow({ symbol: 'AAPL', key: 'w2|AAPL', alert_id: 'w2' });
    expect(filterRows([A, other], { watcher: 'w2', state: '' })).toEqual([other]);
    expect(filterRows([A, M, X], { watcher: '', state: 'met' })).toEqual([M]);
  });

  it('writes the state with its cooldown, re-arm and warm-up', () => {
    expect(stateText(boardRow({ symbol: 'A', state: 'cooling', cool: 2 }))).toBe(
      'Cooling down (2 bars left)',
    );
    expect(stateText(boardRow({ symbol: 'A', rearm_in: 1 }))).toBe(
      'Not met · re-arms after 1 more false bar',
    );
    expect(stateText(boardRow({ symbol: 'A', hold_in: 2 }))).toBe(
      'Not met · true now, held after 2 more bars',
    );
    expect(stateText(boardRow({ symbol: 'A', state: 'met', warming: true }))).toBe(
      'Met · warming up',
    );
    expect(conditionsText(M)).toBe('1 of 1');
    expect(conditionsText(boardRow({ symbol: 'A', strategy: true, met: null }))).toBe('Strategy');
  });

  it('writes the distance with at most 2 decimals, the ATR only when there is one', () => {
    expect(distanceText(2.345, 0.5)).toBe('2.35% · 0.50 ATR');
    expect(distanceText(-1, null)).toBe('−1.00%');
    expect(distanceText(null, 1)).toBe('—');
  });

  it('prefers the live price to the last close, in the tick, with its age and feed', () => {
    const live = board({ prices: { AAPL: { price: 101.256, time: 1000, feed: 'live' } } });
    expect(priceText(A, live.prices, 1030)).toBe('101.26 · 30 s old');
    expect(feedText(A, live.prices)).toBe('Live');
    expect(priceText(A, {}, (A.closed_at ?? 0) + 600)).toBe('98.00 · 10 min old');
    expect(feedText(A, {})).toBe('—');
    expect(feedText(boardRow({ symbol: 'A', research: true }), {})).toBe('Nightly');
  });

  it('says Telegram per row: off for the watcher, muted, capped, or its state', () => {
    const ok = { state: 'ok', capped: false };
    expect(telegramText(boardRow({ symbol: 'A', telegram: false }), ok)).toBe(
      'Not on for this watcher',
    );
    expect(telegramText(boardRow({ symbol: 'A', muted: true }), ok)).toBe('Muted');
    expect(telegramText(A, { state: 'ok', capped: true })).toBe('Daily cap reached');
    expect(telegramText(A, { state: 'quiet', capped: false })).toBe('Quiet hours');
  });

  it('downloads every column in full precision, in the order shown', () => {
    const t = boardTable([M, A], board());
    expect(t.headers).toContain('Distance %');
    expect(t.rows.map((r) => r[1])).toEqual(['MSFT', 'AAPL']);
    expect(t.rows[1]?.[6]).toBe(2);
  });
});
