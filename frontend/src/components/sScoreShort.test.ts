import { describe, expect, it } from 'vitest';

import type { RulesStrategy } from '../api/strategies.ts';
import { shortsOnSScore } from './sScoreShort.ts';

const S = { indicator: 0, output: 's', ago: 0 };
const level = (value: number) => ({ value, ago: 0 });
const rules = (over: Record<string, unknown>): RulesStrategy =>
  ({
    kind: 'rules',
    profile: 'position',
    indicators: [{ id: 'residual_mr' }, { id: 'sma' }],
    long: { entry: [], exit: [] },
    short: { entry: [], exit: [] },
    filters: [],
    ...over,
  }) as unknown as RulesStrategy; // the sides need only their rules here

describe('shortsOnSScore (QB-D16)', () => {
  it('is a short entry or a filter on residual_mr', () => {
    const short = { entry: [[{ left: S, op: 'gt' as const, right: level(1.25) }]], exit: [] };
    expect(shortsOnSScore(rules({ short }))).toBe(true);
    const onSma = {
      entry: [[{ left: { ...S, indicator: 1 }, op: 'gt' as const, right: level(1) }]],
      exit: [],
    };
    expect(shortsOnSScore(rules({ short: onSma }))).toBe(false);
    const filters = [[{ left: S, op: 'lt' as const, right: level(2) }]];
    expect(shortsOnSScore(rules({ short: onSma, filters }))).toBe(true);
  });

  it('is never a long-only or a Python strategy', () => {
    const long = { entry: [[{ left: S, op: 'lt' as const, right: level(-1.25) }]], exit: [] };
    expect(shortsOnSScore(rules({ long }))).toBe(false);
    expect(
      shortsOnSScore({ kind: 'python', profile: 'position', module: 'm', description: '' }),
    ).toBe(false);
  });
});
