import { apart, failures, lossOf, lossText, verdictText } from './riskView.ts';

const TESTED = {
  method: 'normal',
  periods: 1407,
  broken: 90,
  expected: 70.35,
  kupiec: 0.02,
  christoffersen: 0.4,
  z2: -0.3,
  z2_p: 0.01,
  verdict: 'low',
  together: false,
  deep: true,
} as const;
const WALK = {
  ahead: 'week',
  start: '2000-01-03',
  end: '2026-12-21',
  measured: 1,
  stood_in: 0,
  tested: [TESTED],
} as const;
const walks = (t: object) =>
  [{ ...WALK, tested: [{ ...TESTED, ...t }] }] as unknown as Parameters<typeof failures>[0];

test('a number that failed is said with its counts, one that holds is not', () => {
  expect(failures(walks({}), 'Now')).toEqual([
    'Now, a week (Normal): the VaR has been too low, broken 90 times of 1,407, 70 expected.',
    'Now, a week (Normal): the losses beyond the VaR were deeper than the ES.',
  ]);
  expect(failures(walks({ verdict: 'high', deep: false }), 'Now')).toEqual([
    'Now, a week (Normal): the VaR has been too high, broken 90 times of 1,407, 70 expected.',
  ]);
  for (const verdict of ['holds', 'few'])
    expect(failures(walks({ verdict, deep: false, together: true }), 'Now')).toEqual([]);
});

test('the verdict in the table', () => {
  expect(verdictText({ ...TESTED, together: true })).toBe(
    'Too low; breaks come together; ES too low',
  );
  expect(verdictText({ ...TESTED, verdict: 'few', deep: false })).toBe('Too few to tell');
});

test('the loss typed, and the same one in the other unit', () => {
  const of = (text: string, unit: 'percent' | 'ils' = 'percent') =>
    lossOf({ text, unit, over: 'year' });
  expect([of('20'), of('100'), of('101'), of('0'), of(''), of('x')]).toEqual([
    20,
    100,
    null,
    null,
    null,
    null,
  ]);
  expect(of('30000', 'ils')).toBe(30000);
  const r = { loss: 0.123456, covered: 10_000 } as Parameters<typeof lossText>[0];
  expect([lossText(r, 'percent'), lossText(r, 'ils')]).toEqual(['12.35', '1235']);
});

test('the formula and the past are said to differ from twice as often and a point', () => {
  expect(apart(0.0193, 0.052)).toMatch('far more often');
  expect(apart(0.1, 0.04)).toMatch('far less often');
  expect(apart(0.001, 0.009)).toBeNull();
  expect(apart(0.04, 0.07)).toBeNull();
  expect(apart(0.02, 0)).toMatch('far less often');
});
