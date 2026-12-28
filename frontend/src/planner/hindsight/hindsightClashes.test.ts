import { DEFAULT_HINDSIGHT, missing, type HindsightLimits } from '../../store/hindsightStore.ts';
import { blocked, clash, limitsOn, limitsText, type Limit } from './hindsightClashes.ts';

const STOCK = { symbol: 'AAPL', currency: 'USD' as const, dividendYield: 0, withheld: 0 };
const form = (changes: Partial<HindsightLimits>) => ({
  ...DEFAULT_HINDSIGHT,
  stocks: [STOCK],
  limits: { ...DEFAULT_HINDSIGHT.limits, ...changes },
});
/** One of each, on by itself. */
const ON: Record<Limit, Partial<HindsightLimits>> = {
  switches: { capped: true },
  stocks: { stocks: 2 },
  standing: { standing: true },
  apart: { bestDays: true },
  invested: { invested: true },
  holding: { most: 24 },
  range: { split: 'range' },
  least: { split: 'range', leastShare: 5 },
  kept: { split: 'range', keep: 'always' },
  shares: { split: 'best' },
};
const LIMITS = Object.keys(ON) as Limit[];

describe('the limits that do not go together', () => {
  it('names the limit that is on', () => {
    expect(limitsOn(form({}))).toEqual(new Set());
    for (const limit of LIMITS) expect(limitsOn(form(ON[limit]))).toContain(limit);
    expect(limitsOn({ ...form(ON.range), stocks: [{ ...STOCK, least: 5 }] })).toContain('least');
  });

  it('blocks both ways, never by itself, and says what to change', () => {
    for (const limit of LIMITS) expect(blocked(form({}), limit)).toBeNull();
    for (const one of LIMITS) {
      expect(blocked(form(ON[one]), one)).toBeNull();
      for (const other of LIMITS) {
        const why = blocked(form(ON[one]), other);
        if (why !== null) expect(why).toMatch(/\. To change this, .+\.$/);
        if (one !== 'least' && other !== 'least') {
          expect(why === null).toBe(blocked(form(ON[other]), one) === null);
        }
      }
    }
  });

  it('takes no weights for a whole index', () => {
    const index = Array.from({ length: 61 }, (_, k) => ({ ...STOCK, symbol: `S${String(k)}` }));
    for (const limit of LIMITS) {
      const why = blocked({ ...form({}), stocks: index }, limit);
      if (['range', 'least', 'kept', 'shares'].includes(limit)) {
        expect(why).toMatch(/^Weights are for at most 60 stocks\. To change this/);
      } else expect(why).toBeNull();
      expect(blocked({ ...form({}), stocks: index.slice(1) }, limit)).toBeNull();
    }
    // Weights that were on when the index was added: the form says so, and does not run.
    const deposits = [{ date: '2020-01-01', amount: 1 }];
    const left = { ...form({ split: 'best' }), stocks: index, deposits };
    expect(missing(left)).toMatch(/^Weights are for at most 60 stocks/);
    expect(missing({ ...left, stocks: index.slice(1) })).toBeNull();
  });

  it('finds two that are on together', () => {
    for (const limit of LIMITS) expect(clash(form(ON[limit]))).toBeNull();
    expect(clash(form({ ...ON.least, stocks: 3 }))).toBe(
      'A stock that must be in every purchase is one of the few: change one of the two limits.',
    );
  });

  it('lets through what can be searched', () => {
    const together: [Limit, Limit][] = [
      ['stocks', 'range'],
      ['stocks', 'holding'],
      ['range', 'invested'],
      ['kept', 'invested'],
      ['standing', 'holding'],
      ['range', 'holding'],
    ];
    for (const [one, other] of together) expect(blocked(form(ON[one]), other)).toBeNull();
  });
});

it('says the limits in words', () => {
  expect(limitsText(form({}))).toBe('');
  expect(limitsText(form({ split: 'range', leastShare: 5, stocks: 1, least: 1 }))).toBe(
    'each stock 5.00% to 40.00% of a purchase, at most 1 stock, held at least 1 month',
  );
  expect(limitsText(form({ split: 'fixed' }))).toBe('your own weights');
  expect(limitsText(form({ capped: true, switches: 0, most: 24 }))).toBe(
    'at most 0 switches, held at most 24 months',
  );
});
