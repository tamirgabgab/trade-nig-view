import type { SizeResponse } from '../api/tradeSize.ts';

/** A `/trade-plan/size` answer as the backend gives it: 50 shares bound by the thin ladder. */
export function sizeBody(change: Partial<SizeResponse> = {}): SizeResponse {
  return {
    side: 'long',
    day: '2026-11-20',
    fresh: { price: 99.5, age_s: 30, source: 'live', fresh: true },
    price: 100,
    resized: false,
    reward_risk: 2,
    units: 12,
    binding: 'ladder',
    rows: [
      { id: 'max_loss', money: 100, units: 40 },
      { id: 'position_cap', money: 2500, units: 25 },
      { id: 'largest_order', money: 25_000, units: 250 },
      { id: 'cash', money: 9500, units: 95 },
      { id: 'kelly', money: null, units: null },
      { id: 'ladder', money: 25, units: 12 },
    ],
    kelly: null,
    neither: null,
    ladder: { level: 'thin', cap: 0.25, criteria: [] },
    refused: null,
    account: { source: 'settings', name: null, equity: 10_000, cash: 10_000 },
    counted: [],
    check: { passed: true, exit: false, reasons: [], loss: 30, day_risk: 30, correlated: 30 },
    ...change,
  };
}
