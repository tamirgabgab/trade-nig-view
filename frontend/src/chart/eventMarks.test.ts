import { describe, expect, it } from 'vitest';

import type { Interval } from '../api/bars.ts';
import { localDate } from '../components/formatClock.ts';
import { periodEnd, placeMarks, type MarkAt } from './eventMarks.ts';
import { intervalSeconds } from './syncTime.ts';

const NY = 'America/New_York';
const at = (iso: string) => Math.floor(Date.parse(iso) / 1000);

describe('placeMarks on daily bars', () => {
  const days = ['2026-11-19', '2026-11-20', '2026-11-23', '2026-11-24', '2026-11-25'];
  it('puts a day on its bar and leaves a weekend or a holiday out', () => {
    const marks: MarkAt[] = [
      { day: '2026-11-20', edge: 'first' },
      { day: '2026-11-21', edge: 'first' }, // Saturday: no bar holds it
      { day: '2026-11-26', edge: 'first' }, // after the last bar
      { day: '2026-11-01', edge: 'first' }, // before the first
    ];
    expect(placeMarks(days, '1D', NY, marks)).toEqual([1, null, null, null]);
  });
  it("reads a fill's instant as its exchange day", () => {
    // 19:30 New York on Friday the 20th is Saturday 00:30 UTC: still Friday's bar.
    const late = { seconds: at('2026-11-21T00:30:00Z') };
    expect(placeMarks(days, '1D', NY, [late])).toEqual([1]);
    expect(placeMarks(days, '1D', 'Asia/Jerusalem', [late])).toEqual([null]); // Saturday there
  });
  it('a week or a month bar holds its period, the last one too', () => {
    const weeks = ['2026-11-09', '2026-11-16', '2026-11-23'];
    expect(placeMarks(weeks, '1W', NY, [{ day: '2026-11-27', edge: 'first' }])).toEqual([2]);
    expect(placeMarks(weeks, '1W', NY, [{ day: '2026-11-30', edge: 'first' }])).toEqual([null]);
    expect(periodEnd('2026-11-02', '1M')).toBe('2026-12-01');
    expect(placeMarks(['2026-10-01', '2026-11-02'], '1M', NY, [{ day: '2026-11-30', edge: 'last' }]))
      .toEqual([1]); // prettier-ignore
  });
});

describe('placeMarks on intraday bars', () => {
  // Two half hours of Friday 20/11/2026 (New York) and the first of Monday 23/11.
  const times = [
    at('2026-11-20T14:30:00Z'),
    at('2026-11-20T20:30:00Z'),
    at('2026-11-23T14:30:00Z'),
  ];
  it('puts an instant on the bar that holds it, nothing in a gap', () => {
    const marks: MarkAt[] = [
      { seconds: at('2026-11-20T14:45:00Z') },
      { seconds: at('2026-11-20T15:15:00Z') }, // no bar of the data holds it
      { seconds: at('2026-11-20T14:30:00Z') },
    ];
    expect(placeMarks(times, '30m', NY, marks)).toEqual([0, null, 0]);
  });
  it("puts a day on its first bar, or its last at the day's close", () => {
    expect(
      placeMarks(times, '30m', NY, [
        { day: '2026-11-20', edge: 'first' },
        { day: '2026-11-20', edge: 'last' },
        { day: '2026-11-21', edge: 'first' },
      ]),
    ).toEqual([0, 1, null]);
  });
});

/** A seeded generator (mulberry32): the same cases on every run. */
function random(seed: number) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

describe('property: a marker never sits on a bar that starts after its time, nor one that ended', () => {
  const intervals: Interval[] = ['5m', '30m', '1h', '1D', '1W'];
  it.each(intervals)('%s', (interval) => {
    const next = random(intervals.indexOf(interval) + 7);
    for (let run = 0; run < 50; run += 1) {
      // Bars with random gaps, as UTC seconds (intraday) or exchange days.
      const step = interval === '1W' ? 7 * 86_400 : intervalSeconds(interval);
      let t = at('2026-01-05T14:30:00Z');
      const starts: number[] = [];
      for (let i = 0; i < 40; i += 1) {
        starts.push(t);
        t += step * (1 + Math.floor(next() * 3));
      }
      const intraday = interval.endsWith('m') || interval.endsWith('h');
      const times = intraday ? starts : [...new Set(starts.map((s) => localDate(s, NY)))];
      const span = (starts.at(-1) ?? 0) - (starts[0] ?? 0);
      const marks = Array.from({ length: 30 }, () => ({
        seconds: (starts[0] ?? 0) - step + Math.floor(next() * (span + 3 * step)),
      }));
      placeMarks(times, interval, NY, marks).forEach((i, k) => {
        if (i === null) return;
        const s = marks[k]?.seconds ?? 0;
        if (intraday) {
          expect(starts[i]).toBeLessThanOrEqual(s); // the bar starts at or before its time
          expect(s).toBeLessThan((starts[i] ?? 0) + step); // and has not ended
        } else {
          const day = localDate(s, NY);
          expect(String(times[i]) <= day).toBe(true);
          expect(day < periodEnd(String(times[i]), interval)).toBe(true);
        }
      });
    }
  });
});
