import { applyChanges, EMPTY_BOARD, fromSnapshot, type Board } from '../api/board.ts';
import { setSymbolNames } from '../components/symbolName.ts';
import { boardCondition, boardRow, boardSnapshot } from '../test/boardBody.ts';
import {
  blocking,
  blockingText,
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

const away = (sigma: number | null) => [boardCondition({ sigma })];
const HOLDS = { state: 'met', met: 1, needed: 0, deciding: null } as const;

const A = boardRow({ symbol: 'AAPL', conditions: away(2) });
const M = boardRow({ symbol: 'MSFT', ...HOLDS, conditions: away(-1) });
const N = boardRow({ symbol: 'NVDA', conditions: away(null) });
const X = boardRow({ symbol: 'XOM', state: 'no_data', needed: null, reason: 'no bars' });
const P = boardRow({ symbol: 'PEP', state: 'paused', conditions: away(0.1) });

const board = (over: Partial<Board> = {}): Board => ({
  ...fromSnapshot(boardSnapshot([A, M, N, X, P])),
  ...over,
});

describe('the board events', () => {
  it('replaces and removes rows, merges prices and keeps Telegram unless it changed', () => {
    const b = board();
    const moved = { ...A, conditions: away(0.5) };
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
  it('sorts by the conditions still needed, not by the rows that miss, then the distance', () => {
    const two = boardRow({ symbol: 'TWO', total: 2, needed: 2, conditions: away(0.1) });
    // an "any of": three rows miss, one is enough
    const any = boardRow({ symbol: 'ANY', total: 3, needed: 1, conditions: away(1.5) });
    const never = boardRow({ symbol: 'NIL', needed: null, deciding: null });
    const held = boardRow({ symbol: 'HLD', ...HOLDS, state: 'not_met', hold_in: 2 });
    const order = sortRows([never, two, A, any, held, M], 'closest', true, board());
    expect(order.map((r) => r.symbol)).toEqual(['MSFT', 'HLD', 'ANY', 'AAPL', 'TWO', 'NIL']);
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
    const two = boardRow({ symbol: 'TWO', conditions: away(3) });
    const by = (up: boolean) =>
      sortRows([A, M, two, N], 'distance', up, board()).map((r) => r.symbol);
    expect(by(true)).toEqual(['AAPL', 'TWO', 'MSFT', 'NVDA']);
    expect(by(false)).toEqual(['TWO', 'AAPL', 'MSFT', 'NVDA']);
    expect(sortRows([M, A], 'symbol', true, board()).map((r) => r.symbol)).toEqual([
      'AAPL',
      'MSFT',
    ]);
  });

  it('sorts by the symbol’s name on screen, and writes its ticker in the file (FL1)', () => {
    setSymbolNames([{ symbol: '^GSPC', display: 'SPX' }]);
    const G = boardRow({ symbol: '^GSPC' });
    const order = sortRows([X, G, A], 'symbol', true, board());
    expect(order.map((r) => r.symbol)).toEqual(['AAPL', '^GSPC', 'XOM']);
    expect(boardTable([G], board()).rows[0]?.[1]).toBe('^GSPC');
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

  it('writes a state machine’s state, and that it fired on entering it (LK14)', () => {
    const machine = { state: 'Pullback', bars: 3, left: 17, after: 'Idle', remembered: [] };
    expect(stateText(boardRow({ symbol: 'A', machine }))).toBe('Pullback (17 bars left)');
    expect(stateText(boardRow({ symbol: 'A', state: 'fired', machine }))).toBe(
      'Fired · Pullback (17 bars left)',
    );
    expect(stateText(boardRow({ symbol: 'A', machine: { state: 'Idle' } }))).toBe('Idle');
    expect(stateText(boardRow({ symbol: 'A', machine: { state: null } }))).toBe('Not known yet');
  });

  it('says how many conditions are needed when they are not the rows that miss', () => {
    expect(conditionsText(boardRow({ symbol: 'A', total: 3, needed: 1 }))).toBe(
      '0 of 3 · needs 1 more',
    );
    expect(conditionsText(boardRow({ symbol: 'A', total: 3, needed: 3 }))).toBe('0 of 3');
    expect(conditionsText(boardRow({ symbol: 'A', needed: null }))).toBe('0 of 1');
  });

  it('writes a distance in its own units, σ and ATR, or a sequence’s progress', () => {
    const text = (c: Parameters<typeof boardCondition>[0]) => distanceText(A, boardCondition(c));
    expect(text({ gap: 2.345 })).toBe('2.35 · 1.25σ · 0.50 ATR');
    expect(text({ kind: 'number', gap: -1, sigma: -0.456, atr: null })).toBe('−1.00 · −0.46σ');
    expect(text({ kind: 'percent', gap: 0.42, sigma: null, atr: null })).toBe('0.42%');
    expect(text({ gap: null })).toBe('—');
    expect(text({ gap: null, note: '1 of 2 steps, 4 bars left' })).toBe(
      '1 of 2 steps, 4 bars left',
    );
  });

  it('names the condition that blocks with its value, or why there is none', () => {
    const row = (c: Parameters<typeof boardCondition>[0], over = {}) =>
      boardRow({ symbol: 'A', conditions: [boardCondition(c)], ...over });
    expect(blockingText(A)).toBe('Price > SMA 20');
    expect(blockingText(row({ label: 'RSI 14 < 30.00', kind: 'number', left: 36 }))).toBe(
      'RSI 14 < 30.00 (36.00)',
    );
    expect(
      blockingText(row({ label: 'Sector in {Energy}', kind: 'number', value_text: 'Utilities' })),
    ).toBe('Sector in {Energy} (Utilities)');
    expect(blockingText(M)).toBe('None: the rule holds');
    expect(blockingText({ ...M, hold_in: 1 })).toBe('Held for 1 more bar');
    expect(blockingText(row({}, { deciding: null }))).toBe('No single condition');
    expect(blockingText(row({}, { deciding: null, needed: null }))).toBe('It can never hold');
    expect(blockingText(boardRow({ symbol: 'A', needed: null, deciding: null, groups: [] }))).toBe(
      '—',
    );
  });

  it('turns the sign of a condition that blocks by holding (a not)', () => {
    const held = boardRow({
      symbol: 'A',
      conditions: [boardCondition({ met: true, gap: -2, sigma: -1, pct: null, atr: -0.5 })],
    });
    const c = blocking(held);
    expect(c).toMatchObject({ label: 'not Price > SMA 20', gap: 2, sigma: 1, pct: null, atr: 0.5 });
    expect(blocking(M)).toBeNull();
  });

  it('says that a crossing under a not clears by itself, and sorts it after a known distance', () => {
    const note = 'clears on the next bar';
    const none = { gap: null, sigma: null, pct: null, atr: null, note };
    const crossed = boardRow({
      symbol: 'NOW',
      conditions: [boardCondition({ met: true, ...none })],
    });
    const c = blocking(crossed);
    expect(c).toMatchObject({ label: 'not Price > SMA 20', ...none });
    expect(c && distanceText(crossed, c)).toBe(note);
    expect(sortRows([crossed, A], 'closest', true, board()).map((r) => r.symbol)).toEqual([
      'AAPL',
      'NOW',
    ]);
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
    expect(t.rows.map((r) => r[1])).toEqual(['MSFT', 'AAPL']);
    const cells = (i: number) =>
      Object.fromEntries(t.headers.map((h, k) => [h, t.rows[i]?.[k]] as const));
    expect(cells(1)).toMatchObject({
      'Conditions needed': 1,
      Blocking: 'Price > SMA 20',
      Distance: 2,
      'Distance σ': 2,
      'Distance ATR': 0.5,
      'Distance %': 2,
      'Last price': 98,
    });
    expect(cells(0)).toMatchObject({ 'Conditions needed': 0, Blocking: null, Distance: null });
  });
});
