import { describe, expect, it } from 'vitest';

import { DEFAULT_COSTS, earlierCut, type BacktestQuery } from './backtest.ts';
import type { Strategy } from './strategies.ts';

const STRATEGY: Strategy = { kind: 'python', profile: 'position', module: 'm', description: '' };
const RUN: BacktestQuery = {
  symbol: 'AAPL',
  interval: '1D',
  strategy: STRATEGY,
  settings: DEFAULT_COSTS,
  start: null,
  until: null,
};

describe('earlierCut', () => {
  it("keeps a replay's cut only for a step forward of the same run", () => {
    const at = (cursor: string | number) => ({ ...RUN, cursor });
    expect(earlierCut(at('2024-01-02'), at('2024-01-03'))).toBe(true);
    expect(earlierCut(at('2024-01-03'), at('2024-01-03'))).toBe(true);
    expect(earlierCut(at(1_700_000_000), at(1_700_003_600))).toBe(true);
    // A step back would show the future.
    expect(earlierCut(at('2024-01-03'), at('2024-01-02'))).toBe(false);
    expect(earlierCut(at(1_700_003_600), at(1_700_000_000))).toBe(false);
    // Another run, the full run, or nothing before.
    expect(earlierCut({ ...at('2024-01-02'), symbol: 'MSFT' }, at('2024-01-03'))).toBe(false);
    expect(
      earlierCut(
        { ...at('2024-01-02'), settings: { ...DEFAULT_COSTS, capital: 1 } },
        at('2024-01-03'),
      ),
    ).toBe(false);
    expect(earlierCut(RUN, at('2024-01-03'))).toBe(false);
    // The same run asked again: equal settings in a new object.
    expect(
      earlierCut({ ...at('2024-01-02'), settings: { ...DEFAULT_COSTS } }, at('2024-01-03')),
    ).toBe(true);
    expect(earlierCut(null, at('2024-01-03'))).toBe(false);
  });
});
