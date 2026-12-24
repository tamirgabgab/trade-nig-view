import {
  barSeconds,
  firstIndexFrom,
  isRangeId,
  logicalRangeFrom,
  RANGE_INTERVAL,
  RANGES,
  rangeStart,
  restoreRange,
  saveRange,
} from './visibleRange.ts';

const DAY = 86_400;
const utc = (iso: string) => Date.parse(iso) / 1000;

/** Hourly US session bars (13:30–19:30 UTC) for the given dates. */
function hourly(dates: string[]): number[] {
  return dates.flatMap((date) =>
    [13, 14, 15, 16, 17, 18, 19].map((h) => utc(`${date}T${String(h)}:30:00Z`)),
  );
}

describe('barSeconds', () => {
  it('reads dates as 00:00 UTC and passes intraday seconds through', () => {
    expect(barSeconds('2026-11-20')).toBe(utc('2026-11-20T00:00:00Z'));
    expect(barSeconds(1_770_301_800)).toBe(1_770_301_800);
  });
});

describe('range ids', () => {
  it('lists every button with an interval', () => {
    for (const id of RANGES) expect(RANGE_INTERVAL[id]).toBeDefined();
    expect(isRangeId('YTD')).toBe(true);
    expect(isRangeId('2Y')).toBe(false);
    expect(isRangeId(null)).toBe(false);
  });
});

describe('rangeStart', () => {
  // Mon 2026-11-16 … Fri 2026-11-20, plus the previous Thu/Fri; weekend has no bars.
  const week = hourly([
    '2026-11-12',
    '2026-11-13',
    '2026-11-16',
    '2026-11-17',
    '2026-11-18',
    '2026-11-19',
    '2026-11-20',
  ]);

  it('counts trading sessions for 1D and 5D, skipping the weekend', () => {
    expect(rangeStart('1D', week)).toBe(utc('2026-11-20T13:30:00Z'));
    expect(rangeStart('5D', week)).toBe(utc('2026-11-16T13:30:00Z'));
  });

  /** Bars every half hour from `from` up to (not including) `to`. */
  const every30 = (from: string, to: string) => {
    const bars: number[] = [];
    for (let t = utc(from); t < utc(to); t += 1800) bars.push(t);
    return bars;
  };
  const NEW_YORK = { timezone: 'America/New_York', sessionStart: null };

  it("counts a US stock's extended session on New York's date, past 00:00 UTC (V5a-4)", () => {
    // Winter: 04:00-20:00 New York is 09:00-01:00 UTC.
    const bars = [
      ...every30('2026-12-02T09:00:00Z', '2026-12-03T01:00:00Z'),
      ...every30('2026-12-03T09:00:00Z', '2026-12-04T01:00:00Z'),
    ];
    // 1D is all of Thursday the 3rd, not the after-hours hour past midnight UTC.
    expect(rangeStart('1D', bars, NEW_YORK)).toBe(utc('2026-12-03T09:00:00Z'));
    expect(rangeStart('1D', bars)).toBe(utc('2026-12-04T00:00:00Z')); // UTC dates: the old cut
  });

  it('counts a session over midnight from its start, Sunday evening in Monday (V5a-4)', () => {
    // CME futures: 18:00 to 17:00 New York (23:00 to 22:00 UTC in winter), from Sunday.
    const futures = { timezone: 'America/New_York', sessionStart: '18:00' };
    const thursday = every30('2026-12-04T23:00:00Z', '2026-12-05T22:00:00Z'); // to Fri 17:00
    const sunday = every30('2026-12-06T23:00:00Z', '2026-12-07T22:00:00Z'); // to Mon 17:00
    const monday = every30('2026-12-07T23:00:00Z', '2026-12-08T22:00:00Z'); // to Tue 17:00
    expect(rangeStart('1D', [...thursday, ...sunday, ...monday], futures)).toBe(
      utc('2026-12-07T23:00:00Z'),
    );
    // Monday's session starts on Sunday at 18:00: its evening is not a session of its own.
    expect(rangeStart('1D', [...thursday, ...sunday], futures)).toBe(utc('2026-12-06T23:00:00Z'));
  });

  it('waits for the first counted session to be complete (an older page may hold its start)', () => {
    // Only part of Monday is loaded: 5D cannot start there.
    const bars = hourly(['2026-11-16', '2026-11-17', '2026-11-18', '2026-11-19', '2026-11-20']);
    expect(rangeStart('5D', bars.slice(2))).toBe(Number.NEGATIVE_INFINITY);
  });

  it('needs more history when fewer sessions are loaded than the range asks for', () => {
    expect(rangeStart('5D', hourly(['2026-11-19', '2026-11-20']))).toBe(Number.NEGATIVE_INFINITY);
  });

  it('counts calendar months back from the last bar, clamping the day to the month end', () => {
    const last = [utc('2026-05-31T00:00:00Z')];
    expect(rangeStart('1M', last)).toBe(utc('2026-04-30T00:00:00Z'));
    expect(rangeStart('3M', last)).toBe(utc('2026-02-28T00:00:00Z'));
    expect(rangeStart('6M', last)).toBe(utc('2025-11-30T00:00:00Z'));
    expect(rangeStart('1Y', last)).toBe(utc('2025-05-31T00:00:00Z'));
    expect(rangeStart('5Y', last)).toBe(utc('2021-05-31T00:00:00Z'));
  });

  it('starts YTD on 1 January and All at the first bar ever', () => {
    expect(rangeStart('YTD', [utc('2026-11-20T00:00:00Z')])).toBe(utc('2026-01-01T00:00:00Z'));
    expect(rangeStart('All', week)).toBe(Number.NEGATIVE_INFINITY);
    expect(rangeStart('1Y', [])).toBe(Number.NEGATIVE_INFINITY);
  });
});

describe('firstIndexFrom / logicalRangeFrom', () => {
  const times = [0, DAY, 2 * DAY, 3 * DAY, 4 * DAY];

  it('finds the first bar at or after the start', () => {
    expect(firstIndexFrom(times, -1)).toBe(0);
    expect(firstIndexFrom(times, DAY)).toBe(1);
    expect(firstIndexFrom(times, DAY + 1)).toBe(2);
    expect(firstIndexFrom(times, 10 * DAY)).toBe(5);
  });

  it('frames the range with half a bar on the left and the right offset', () => {
    expect(logicalRangeFrom(times, 2 * DAY, 5)).toEqual({ from: 1.5, to: 9 });
    expect(logicalRangeFrom(times, Number.NEGATIVE_INFINITY, 5)).toEqual({ from: -0.5, to: 9 });
    // A start after the last bar still shows the last bar.
    expect(logicalRangeFrom(times, 99 * DAY, 5)).toEqual({ from: 3.5, to: 9 });
    expect(logicalRangeFrom([], 0, 5)).toEqual({ from: -0.5, to: 5 });
  });
});

describe('the view a layout saves (QW7-9)', () => {
  const bars = (count: number, first = 0) =>
    Array.from({ length: count }, (_, i) => ({ time: (first + i) * 60 }));
  const times = (count: number, first = 0) => bars(count, first).map((bar) => bar.time);
  const look = { rightMargin: 5, barsAtOpen: 150 };

  it('comes back as it was, the room after the newest bar included', () => {
    for (const range of [
      { from: 40, to: 104 }, // the usual margin
      { from: 40, to: 160 }, // pulled to the left
      { from: 40, to: 99 }, // no room at all: it stays so
      { from: 10, to: 60 }, // inside the history
    ]) {
      const saved = saveRange(bars(100), range);
      expect(saved).not.toBeNull();
      if (saved !== null) expect(restoreRange(times(100), saved, look)).toEqual(range);
    }
    expect(saveRange([], { from: 0, to: 5 })).toBeNull();
  });

  it('on the newest bar, bars that came since move it: the zoom and the room stay', () => {
    const saved = { from: 40 * 60, to: 99 * 60, ahead: 5 };
    expect(restoreRange(times(130), saved, look)).toEqual({ from: 70, to: 134 });
  });

  it('inside the history it stays on its bars, however many came since', () => {
    const saved = { from: 10 * 60, to: 60 * 60, ahead: null };
    expect(restoreRange(times(130), saved, look)).toEqual({ from: 10, to: 60 });
  });

  it('on the newest bar with its own bars no longer loaded, the zoom of a new chart', () => {
    const saved = { from: 40 * 60, to: 99 * 60, ahead: 5 };
    expect(restoreRange(times(1000, 5000), saved, look)).toEqual({ from: 850, to: 1004 });
    expect(restoreRange(times(20, 5000), saved, look)).toEqual({ from: 0, to: 24 });
  });

  it("saved before the room was: Settings' margin when it ends on the newest bar", () => {
    const saved = { from: 40 * 60, to: 99 * 60, ahead: null };
    expect(restoreRange(times(100), saved, look)).toEqual({ from: 40, to: 104 });
  });
});
