import { describe, expect, it } from 'vitest';

import type { SavedRun } from '../api/savedRuns.ts';
import { cumulative, difference, runDiff, runTitle, toSeconds } from './runDiff.ts';
import { setSymbolNames } from './symbolName.ts';

const run = (request: Record<string, unknown>, bars: number, code: string | null = null) =>
  ({
    row: { summary: { bars, first: '2020-01-02', last: '2021-01-04', code } },
    request,
  }) as unknown as SavedRun;

describe('runDiff (XY2)', () => {
  it('puts a day and epoch seconds on one axis, as returns from each capital', () => {
    expect(toSeconds('1970-01-02')).toBe(86_400);
    expect(toSeconds(90_000)).toBe(90_000);
    expect(cumulative(['1970-01-02', 172_800], [100, 150], 100)).toEqual({
      x: [86_400, 172_800],
      y: [0, 0.5],
    });
  });

  it('lists every setting that differs, the bars and a Python file edited between them', () => {
    const a = run({ symbol: 'AAPL', settings: { capital: 100_000, cost_pct: 0.05 } }, 250);
    const b = run(
      { symbol: 'AAPL', settings: { capital: 50_000, cost_pct: 0.05 }, start: '2020-01-02' },
      260,
      'abc123def456',
    );
    expect(runDiff(a, b)).toEqual([
      { key: 'settings.capital', a: '100,000.00', b: '50,000.00' },
      { key: 'bars', a: '250', b: '260' },
      { key: 'start', a: '—', b: '"2020-01-02"' },
      { key: 'python file', a: '—', b: 'abc123def456' },
    ]);
    expect(runDiff(a, a)).toEqual([]);
  });

  it('keeps a difference the screen’s rounding would hide, written as typed', () => {
    const a = run({ symbol: 'AAPL', settings: { per_unit: 0.005, cost_pct: 0.0035 } }, 250);
    const b = run({ symbol: 'AAPL', settings: { per_unit: 0.008, cost_pct: 0.0035 } }, 250);
    expect(runDiff(a, b)).toEqual([{ key: 'settings.per_unit', a: '0.005', b: '0.008' }]);
  });

  it('names a run with its symbol’s short name (FL1)', () => {
    setSymbolNames([{ symbol: '^GSPC', display: 'SPX' }]);
    const summary = { strategy: 'Breakout', symbol: '^GSPC', interval: '1D' };
    const row = { name: null, summary } as SavedRun['row'];
    expect(runTitle(row)).toBe('Breakout · SPX 1D');
  });

  it('differences only between two numbers', () => {
    expect(difference(0.1, 0.25)).toBeCloseTo(0.15, 12);
    expect(difference(null, 1)).toBeNull();
  });
});
