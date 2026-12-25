import type { LedgerPerformance } from '../api/ledger.ts';
import { monthReturns, portfolioDays } from './portfolioDays.ts';

/** A ledger from days of [date, return, put in]. */
function ledger(rows: readonly (readonly [string, number, number?])[], balances: string[] = []) {
  let value = 0;
  let invested = 0;
  let growth = 1;
  const data = { days: [], value: [], invested: [], growth: [] } as unknown as LedgerPerformance;
  for (const [day, ret, flow = 0] of rows) {
    value = (value + flow) * (1 + ret);
    invested += flow;
    growth *= 1 + ret;
    data.days.push(day);
    data.value.push(value);
    data.invested.push(invested);
    data.growth.push(growth);
  }
  data.anchors = balances.map((day) => ({ day, anchored: true })) as typeof data.anchors;
  return data;
}

const LATE = '2030-01-01';

describe('the days of the portfolio (WV5)', () => {
  it('colours a day by its return, and a deposit by nothing', () => {
    const days = portfolioDays(
      ledger([
        ['2026-01-01', 0.01, 1000],
        ['2026-01-02', 0, 500],
        ['2026-01-05', -0.02],
      ]),
      LATE,
    );
    expect(days.map((d) => d.ret)).toEqual([expect.closeTo(0.01), 0, expect.closeTo(-0.02)]);
    expect(days.map((d) => d.made)).toEqual([
      expect.closeTo(10),
      expect.closeTo(0),
      expect.closeTo(-30.2),
    ]);
  });

  it('drops a weekend a fee only trickled on, and keeps one that moved or has a balance', () => {
    const rows = [
      ['2026-01-02', 0.01, 1000],
      ['2026-01-03', -0.00002],
      ['2026-01-04', 0.03],
      ['2026-01-05', -0.00002],
      ['2026-01-10', 0],
    ] as const;
    const days = portfolioDays(ledger(rows, ['2026-01-10']), LATE);
    expect(days.map((d) => d.date)).toEqual([
      '2026-01-02',
      '2026-01-04',
      '2026-01-05',
      '2026-01-10',
    ]);
    // A weekday that only the fee touched has a square, neither up nor down.
    expect(days[2]?.ret).toBe(0);
    expect(days.map((d) => d.balance)).toEqual([false, false, false, true]);
  });

  it('ends today: a row typed ahead made nothing yet', () => {
    const data = ledger([
      ['2026-01-01', 0.01, 1000],
      ['2026-01-02', 0, 500],
    ]);
    expect(portfolioDays(data, '2026-01-01')).toHaveLength(1);
    expect(monthReturns(data, 2026, '2025-12-31').every((r) => r === null)).toBe(true);
  });

  it('has no return after everything was lost', () => {
    const data = ledger([
      ['2026-01-01', -1, 1000],
      ['2026-01-02', 0, 500],
    ]);
    expect(portfolioDays(data, LATE).map((d) => d.ret)).toEqual([-1, null]);
  });

  it('compounds each month on its own days, over a year’s edge', () => {
    const data = ledger([
      ['2025-12-31', 0.5, 1000],
      ['2026-01-01', 0.1],
      ['2026-01-02', 0.1],
      ['2026-03-02', -0.2],
    ]);
    const months = monthReturns(data, 2026, LATE);
    expect(months[0]).toBeCloseTo(0.21);
    expect(months[1]).toBeNull();
    expect(months[2]).toBeCloseTo(-0.2);
    expect(monthReturns(data, 2025, LATE)[11]).toBeCloseTo(0.5);
  });
});
