import {
  EQUITY_DEFAULTS,
  ESPP_DEFAULTS,
  equityLabel,
  readEquity,
  yearSalary,
} from './equityStore.ts';

describe('equityStore', () => {
  it('reads what was stored, and the defaults for anything damaged', () => {
    expect(readEquity(null)).toEqual(EQUITY_DEFAULTS);
    expect(
      readEquity({ espp: 'NVDA', rsu: '', salary: 30_000, growthPct: 3, points: 2.75 }),
    ).toEqual({ ...EQUITY_DEFAULTS, espp: 'NVDA', salary: 30_000, growthPct: 3, points: 2.75 });
    expect(readEquity({ espp: 4, salary: -1, growthPct: -60, points: 21 })).toEqual(
      EQUITY_DEFAULTS,
    );
  });

  it('reads the ESPP plan field by field, the defaults for a damaged one', () => {
    const stored = {
      esppPlan: { startYear: 2019, contributionPct: 10, leftover: 'refund', sale: 'never' },
      insurance: false,
      indexSymbol: '',
    };
    expect(readEquity(stored)).toEqual({
      ...EQUITY_DEFAULTS,
      esppPlan: { ...ESPP_DEFAULTS, startYear: 2019, contributionPct: 10, leftover: 'refund' },
      insurance: false,
    });
    expect(readEquity({ esppPlan: { offeringMonths: 28, track: 'x', limit: 1 } })).toEqual(
      EQUITY_DEFAULTS,
    );
    // A month or a year with a fraction would ask what the endpoint refuses.
    expect(readEquity({ esppPlan: { offeringMonths: 6.5, startYear: 2019.5 } })).toEqual(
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
