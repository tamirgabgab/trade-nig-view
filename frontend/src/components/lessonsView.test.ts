import { monthName, monthWeeks, rTint, shiftMonth } from './lessonsView.ts';

it('lays a month out in weeks from Monday, by its date strings only', () => {
  const weeks = monthWeeks('2026-11'); // 1 November 2026 is a Sunday
  expect(weeks[0]).toEqual([null, null, null, null, null, null, '2026-11-01']);
  expect(weeks.at(-1)).toEqual(['2026-11-30', null, null, null, null, null, null]);
  expect(weeks.flat().filter(Boolean)).toHaveLength(30);
  expect(monthWeeks('2027-02').flat().filter(Boolean)).toHaveLength(28);
});

it('moves a month across a year', () => {
  expect(shiftMonth('2026-12', 1)).toBe('2027-01');
  expect(shiftMonth('2026-01', -1)).toBe('2025-12');
  expect(monthName('2026-11')).toBe('November 2026');
});

it('tints a gain up and a loss down, full at 1R', () => {
  expect(rTint(0)).toBe('transparent');
  expect(rTint(0.5)).toBe('color-mix(in srgb, var(--color-gain-fill) 30%, var(--color-surface))');
  expect(rTint(-3)).toBe('color-mix(in srgb, var(--color-loss-fill) 50%, var(--color-surface))');
});
