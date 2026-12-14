import type { BoardSnapshot, WatchRow } from '../api/board.ts';

/** A board row as the backend serves it (NT6), with what a test changes. */
export const boardRow = (over: Partial<WatchRow> & Pick<WatchRow, 'symbol'>): WatchRow => ({
  key: `w1|${over.symbol}`,
  alert_id: 'w1',
  title: 'Above SMA',
  interval: '1D',
  research: false,
  strategy: false,
  state: 'not_met',
  rearm_in: null,
  cool: 0,
  warming: false,
  met: 0,
  total: 1,
  pct: 2,
  atr: 0.5,
  deciding: 0,
  conditions: [
    {
      group: 0,
      label: 'Price > SMA 20',
      left: 98,
      right: 100,
      kind: 'price',
      met: false,
      pct: 2,
      atr: 0.5,
      note: null,
    },
  ],
  bar: 1_765_000_000,
  closed_at: 1_765_000_000,
  close: 98,
  decimals: 2,
  checked_at: 1_765_000_100,
  next_check: 1_765_086_400,
  reason: null,
  paused: false,
  muted: false,
  telegram: true,
  ...over,
});

export const boardSnapshot = (rows: WatchRow[], seq = 3): BoardSnapshot => ({
  boot: 'b1',
  seq,
  rows,
  prices: {},
  telegram: { state: 'ok', capped: false },
});
