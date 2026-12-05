import { EQUITY_DEFAULTS, equityLabel, readEquity, yearSalary } from './equityStore.ts';

describe('equityStore', () => {
  it('reads what was stored, and the defaults for anything damaged', () => {
    expect(readEquity(null)).toEqual(EQUITY_DEFAULTS);
    expect(
      readEquity({ espp: 'NVDA', rsu: '', salary: 30_000, growthPct: 3, points: 2.75 }),
    ).toEqual({ espp: 'NVDA', rsu: null, salary: 30_000, growthPct: 3, points: 2.75 });
    expect(readEquity({ espp: 4, salary: -1, growthPct: 'x', points: Number.NaN })).toEqual(
      EQUITY_DEFAULTS,
    );
  });

  it('labels the employer’s stocks, one badge for both', () => {
    expect(equityLabel('NVDA', { espp: 'NVDA', rsu: null })).toBe('ESPP');
    expect(equityLabel('NVDA', { espp: null, rsu: 'NVDA' })).toBe('RSU');
    expect(equityLabel('NVDA', { espp: 'NVDA', rsu: 'NVDA' })).toBe('ESPP·RSU');
    expect(equityLabel('AAPL', { espp: 'NVDA', rsu: 'NVDA' })).toBeNull();
  });

  it('grows the monthly salary to the year asked', () => {
    const data = { ...EQUITY_DEFAULTS, salary: 25_000, growthPct: 10 };
    expect(yearSalary(data, 2026, 2026)).toBe(300_000);
    expect(yearSalary(data, 2028, 2026)).toBeCloseTo(363_000, 6);
    expect(yearSalary(data, 2025, 2026)).toBeCloseTo(300_000 / 1.1, 6);
  });
});
