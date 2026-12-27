import type { HindsightLine } from '../../api/hindsight.ts';
import { HINDSIGHT } from '../../test/hindsightBody.ts';
import {
  autoLog,
  deedsOf,
  largestOf,
  painted,
  paintOf,
  runsOf,
  type Money,
  type Run,
} from './hindsightGraph.ts';

/** Two stocks and cash, held together and one at a time. */
const LINE: HindsightLine = {
  dates: ['2021-01-01', '2021-01-02', '2021-01-03', '2021-01-04', '2021-01-05'],
  net: [90, 100, 190, 200, 150],
  put: [100, 100, 200, 200, 200],
  level: [1, 1.1, 1.2, 1.25, 1.25],
  holdings: [
    { name: 'A', kind: 'stock', values: [60, 80, 0, 0, 50] },
    { name: 'B', kind: 'stock', values: [40, 40, 200, 90, 0] },
    { name: 'Cash', kind: 'cash', values: [0, 0, 0, 120, 110] },
  ],
  even: [90, 95, 180, 190, 180],
  without: null,
  index: null,
};

describe('painted', () => {
  it.each<[Money, number[], number[]]>([
    ['net', LINE.net, LINE.put],
    [
      'real',
      [90, 100 / 1.1, 190 / 1.2, 160, 120],
      [100, 100, 100 + 100 / 1.2, 100 + 100 / 1.2, 100 + 100 / 1.2],
    ],
    ['held', [100, 120, 200, 210, 160], LINE.put],
  ])('the parts of %s add up to its line on every day', (money, total, put) => {
    const got = painted(LINE, money);
    total.forEach((v, i) => {
      expect(got.total[i]).toBeCloseTo(v, 9);
      expect(got.parts.reduce((sum, part) => sum + (part.values[i] ?? 0), 0)).toBeCloseTo(v, 9);
      expect(got.put[i]).toBeCloseTo(put[i] ?? 0, 9);
    });
    // Each stands on the ones before it.
    expect(got.parts[0]?.under).toEqual([0, 0, 0, 0, 0]);
    expect(got.parts[2]?.under[3]).toBeCloseTo((total[3] ?? 0) - (got.parts[2]?.values[3] ?? 0), 9);
    // Each by its value: 60 of 100 in A on the first day.
    expect((got.parts[0]?.values[0] ?? 0) / (total[0] ?? 1)).toBeCloseTo(0.6, 9);
  });

  it('puts nothing net beside what was held before a sale', () => {
    expect(painted(LINE, 'held').even).toBeNull();
    expect(painted(LINE, 'net').even).toEqual(LINE.even);
    expect(painted(LINE, 'real').even?.[1]).toBeCloseTo(95 / 1.1, 9);
    expect(painted(LINE, 'net').index).toBeNull();
  });
});

it('paints a run until the day it closes on, and the largest until the next one is', () => {
  const { parts } = painted(LINE, 'net');
  const said = (runs: Run[]) => runs.map((r) => [r.part.name, r.from, r.to]);
  expect(parts.map((part) => said(runsOf(part)))).toEqual([
    [
      ['A', 0, 2],
      ['A', 3, 4],
    ],
    [['B', 0, 4]],
    [['Cash', 2, 4]],
  ]);
  expect(said(largestOf(parts, 5))).toEqual([
    ['A', 0, 2],
    ['B', 2, 3],
    ['Cash', 3, 4],
  ]);
});

it('Auto is log when the money is low for half of the time', () => {
  const grows = (rate: number) => Array.from({ length: 11 }, (_, year) => (1 + rate) ** year);
  expect(autoLog(grows(0.1))).toBe(false); // 2.6 times
  expect(autoLog(grows(0.4))).toBe(true); // 29 times, 5.4 in the middle
  expect(autoLog([1, 1, 1])).toBe(false);
  expect(autoLog([])).toBe(false);
});

it('names what was done on a day once, and leaves out what changed nothing', () => {
  const deeds = deedsOf(HINDSIGHT.actions, String);
  expect(deeds.map((d) => [d.date, d.text])).toEqual([
    ['2021-01-04', 'Deposit 50000, Buy AAPL'],
    ['2023-01-03', 'Sell AAPL, To cash'],
    ['2024-12-31', 'From cash'],
  ]);
  expect(deeds.map((d) => [d.deposit, d.trade])).toEqual([
    [true, true],
    [false, true],
    [false, false],
  ]);
});

it('gives a name its colour, and cash and the names without one a grey', () => {
  const colours = { AAPL: '3', TSLA: '#123456', Cash: '4' };
  expect(paintOf(colours, 'AAPL')).toBe('var(--color-series-3)');
  expect(paintOf(colours, 'TSLA')).toBe('#123456');
  expect(paintOf(colours, 'Cash')).toBe('var(--color-text-muted)');
  expect(paintOf(colours, 'MSFT')).toBe('var(--color-text-muted)');
});
