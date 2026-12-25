import type { Bar } from '../api/bars.ts';
import {
  barHolding,
  changeSince,
  firstFrom,
  inReach,
  periodSpan,
  periodValues,
  type Period,
} from './barsByTime.ts';

const NY = 'America/New_York';
const TLV = 'Asia/Jerusalem';
const DAY = 86_400;

const bar = (time: Bar['time'], close = 100): Bar => ({
  time,
  open: close,
  high: close + 1,
  low: close - 1,
  close,
  volume: 10,
});
const utc = (text: string) => Date.parse(text) / 1000;
/** Friday to Tuesday, without the weekend. */
const DAYS = ['2026-03-06', '2026-03-09', '2026-03-10'].map((d) => bar(d));
/** Two New York sessions of hourly bars (09:30 to 11:30, EST then EDT). */
const HOURS = [
  '2026-03-06T14:30:00Z',
  '2026-03-06T15:30:00Z',
  '2026-03-09T13:30:00Z',
  '2026-03-09T14:30:00Z',
].map((t) => bar(utc(t)));

describe('barHolding', () => {
  it('finds a day on daily bars, and the bar before it when the market was closed', () => {
    expect(barHolding(DAYS, '2026-03-09', DAY, NY)).toBe(1);
    expect(barHolding(DAYS, '2026-03-08', DAY, NY)).toBe(0);
  });

  it('is on no bar before the first one or after the last one', () => {
    expect(barHolding(DAYS, '2026-03-05', DAY, NY)).toBeNull();
    expect(barHolding(DAYS, '2026-03-11', DAY, NY)).toBeNull();
    // The replay's case: the bars are cut before the cursor.
    expect(barHolding(DAYS.slice(0, 2), '2026-03-10', DAY, NY)).toBeNull();
    expect(barHolding([], '2026-03-10', DAY, NY)).toBeNull();
  });

  it('keeps the day between exchanges, not the moment', () => {
    // Midnight of 10 March in Tel Aviv is still 9 March in New York.
    expect(barHolding(DAYS, '2026-03-10', DAY, TLV)).toBe(2);
    expect(barHolding(DAYS, '2026-03-10', DAY, NY)).toBe(2);
  });

  it('takes a day to its first minute bar, and an instant to the bar that holds it', () => {
    expect(barHolding(HOURS, '2026-03-09', 3600, NY)).toBe(2);
    expect(barHolding(HOURS, utc('2026-03-09T14:10:00Z'), 3600, NY)).toBe(2);
    expect(barHolding(HOURS, utc('2026-03-09T15:29:00Z'), 3600, NY)).toBe(3);
    expect(barHolding(HOURS, utc('2026-03-09T15:30:00Z'), 3600, NY)).toBeNull();
    expect(barHolding(HOURS, '2026-03-10', 3600, NY)).toBeNull();
  });

  it('takes an instant to its exchange day, also after midnight UTC, and to the week that holds it', () => {
    // 20:30 on 9 March in New York.
    expect(barHolding(DAYS, utc('2026-03-10T00:30:00Z'), DAY, NY)).toBe(1);
    const weeks = ['2026-03-02', '2026-03-09'].map((d) => bar(d));
    expect(barHolding(weeks, '2026-03-11', 7 * DAY, NY)).toBe(1);
    expect(barHolding(weeks, '2026-03-16', 7 * DAY, NY)).toBeNull();
  });

  it('agrees with a plain walk over the bars', () => {
    for (let day = 4; day <= 12; day++) {
      const time = `2026-03-${String(day).padStart(2, '0')}`;
      const at = DAYS.findIndex((b) => String(b.time) >= time);
      expect(firstFrom(DAYS, time, NY)).toBe(at < 0 ? DAYS.length : at);
    }
  });
});

describe('periodSpan and periodValues', () => {
  // Ten bars from 2 January 2026 on (every day, for short); closes 100, 110, ... 190.
  const bars = Array.from({ length: 10 }, (_, i) =>
    bar(`2026-01-${String(i + 2).padStart(2, '0')}`, 100 + 10 * i),
  );
  const span = (period: Period, shown = bars, older = false) =>
    periodSpan(shown, period, DAY, NY, older);

  it('lines the first bar up with the first, the second with the second', () => {
    const found = span({ start: '2026-01-03', end: '2026-01-05', over: '2026-01-08' });
    expect(found).toEqual({ start: 1, end: 3, over: 6 });
    if (typeof found === 'string') throw new Error(found);
    // It starts on the chart's price (160) and moves by the old period's percents.
    const values = periodValues(bars, found, 'close');
    expect(values).toHaveLength(3);
    [160, (160 * 120) / 110, (160 * 130) / 110].forEach((v, k) => {
      expect(values[k]).toBeCloseTo(v, 9);
    });
    expect(changeSince(bars, 1, 3, 'close')).toBeCloseTo(130 / 110 - 1, 12);
  });

  it('without an end goes up to the bar it is drawn from', () => {
    expect(span({ start: '2026-01-03', end: null, over: '2026-01-08' })).toEqual({
      start: 1,
      end: 5,
      over: 6,
    });
  });

  it('reads no bar after the last one shown (a replay)', () => {
    const cut = bars.slice(0, 7);
    const found = span({ start: '2026-01-06', end: '2026-12-31', over: '2026-01-07' }, cut);
    expect(found).toEqual({ start: 4, end: 6, over: 5 });
  });

  it('says why it is not drawn', () => {
    const over = '2026-01-08';
    expect(span({ start: '2026-01-03', end: null, over: '2026-01-12' })).toBe('after');
    expect(span({ start: '2026-01-09', end: null, over })).toBe('none');
    expect(span({ start: '2026-01-04', end: '2026-01-03', over })).toBe('none');
    expect(span({ start: '2020-01-01', end: null, over })).toBe('before');
  });

  it('lets the first bar stand for a holiday before it, unless older bars are not loaded', () => {
    const period = { start: '2026-01-01', end: null, over: '2026-01-08' };
    expect(span(period)).toEqual({ start: 0, end: 5, over: 6 });
    expect(span(period, bars, true)).toBe('before');
  });

  it('draws nothing from a price at or below zero', () => {
    const spread = [bar('2026-01-02', 0), bar('2026-01-03', 5), bar('2026-01-04', 6)];
    expect(periodValues(spread, { start: 0, end: 1, over: 2 }, 'close')).toEqual([]);
    expect(changeSince(spread, 0, 1, 'close')).toBeNull();
  });
});

describe('inReach', () => {
  it('counts the bars back to a time by how close the loaded ones stand', () => {
    const t = (days: number) => utc('2026-12-18T21:00:00Z') - days * DAY;
    // 1,000 bars a day over ten days: 100,000 are a hundred days.
    const minutes = Array.from({ length: 10_001 }, (_, i) => bar(t(10 - i / 1000)));
    expect(inReach(minutes, t(99))).toBe(true);
    expect(inReach(minutes, t(101))).toBe(false);
    // One session of 5-second bars: ten days back are eight sessions, not ten full days.
    const session = Array.from({ length: 4680 }, (_, i) => bar(t(0) - (4679 - i) * 5));
    expect(inReach(session, t(10))).toBe(true);
    expect(inReach(session, t(365))).toBe(false);
    expect(inReach(DAYS, '1980-01-01')).toBe(true);
    expect(inReach([], '1930-01-01')).toBe(true); // nothing known yet
  });
});
