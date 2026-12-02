import type { LogicalRange } from '../chart/seriesData.ts';
import { DEFAULT_SYNC, useWorkspaceStore } from '../store/workspaceStore.ts';
import {
  joinChartSync,
  moveChart,
  ownsCrosshair,
  setPointerChart,
  shareHover,
  shareRange,
  sharedRange,
  type SyncMember,
} from './chartSync.ts';

const DAY = 86_400;
const HOUR = 3600;
// Chart 0: daily bars at midnight. Chart 1: hourly bars of 14:00 to 20:00 of the same days.
const daily = Array.from({ length: 10 }, (_, i) => i * DAY);
const hourly = daily.flatMap((day) => Array.from({ length: 7 }, (_, h) => day + (14 + h) * HOUR));

function member(starts: readonly number[], length: number) {
  const followed: (number | null)[] = [];
  const shown: LogicalRange[] = [];
  const m: SyncMember = {
    clock: () => ({ starts, length }),
    follow: (index) => followed.push(index),
    show: (range) => shown.push(range),
  };
  return { m, followed, shown };
}

let leave: (() => void)[];
let day: ReturnType<typeof member>;
let hour: ReturnType<typeof member>;
// A clock of the tests' own: a second apart, so a wheel or a drag of an earlier test no longer leads.
let now = 0;

beforeEach(() => {
  now += 1000;
  vi.spyOn(performance, 'now').mockImplementation(() => now);
  useWorkspaceStore.setState({ grid: '1x2', active: 0, sync: DEFAULT_SYNC });
  day = member(daily, DAY);
  hour = member(hourly, HOUR);
  leave = [joinChartSync(0, day.m), joinChartSync(1, hour.m)];
  setPointerChart(null);
  day.followed.length = 0;
  hour.followed.length = 0;
});

afterEach(() => {
  for (const off of leave) off();
});

describe('the crosshair', () => {
  it('marks the bar at the same time on the other chart, from the chart under the pointer', () => {
    setPointerChart(0); // every chart starts over: no marks, its own crosshair
    expect(day.followed).toEqual([null]);
    expect(hour.followed).toEqual([null]);
    expect(ownsCrosshair(0)).toBe(true);
    expect(ownsCrosshair(1)).toBe(false); // its own reports are the marks coming back
    shareHover(0, 3); // day 3: its first hour
    expect(hour.followed).toEqual([null, 3 * 7]);
    shareHover(1, 5); // not under the pointer: ignored
    expect(day.followed).toEqual([null]);

    setPointerChart(1); // the pointer moved
    expect(hour.followed).toEqual([null, 21, null]);
    expect(day.followed).toEqual([null, null]);
    shareHover(1, 7 * 4 + 6); // day 4, 20:00
    expect(day.followed).toEqual([null, null, 4]);
    setPointerChart(null);
    expect(day.followed).toEqual([null, null, 4, null]);
  });

  it('lets go when the sync is turned off or the pointer’s chart leaves', () => {
    setPointerChart(1);
    day.followed.length = 0;
    shareHover(1, 7);
    expect(day.followed).toEqual([1]);
    useWorkspaceStore.setState({ sync: { ...DEFAULT_SYNC, crosshair: false } });
    shareHover(1, 8);
    shareHover(1, 9); // once
    expect(day.followed).toEqual([1, null]);

    useWorkspaceStore.setState({ sync: DEFAULT_SYNC });
    shareHover(1, 8);
    leave[1]?.(); // chart 2 hidden under the pointer
    expect(day.followed).toEqual([1, null, 1, null]);
  });

  it('shares nothing with one chart shown or the sync off', () => {
    setPointerChart(0);
    hour.followed.length = 0;
    useWorkspaceStore.setState({ sync: { ...DEFAULT_SYNC, crosshair: false } });
    shareHover(0, 3);
    useWorkspaceStore.setState({ grid: '1x1', sync: DEFAULT_SYNC });
    shareHover(0, 3);
    expect(hour.followed).toEqual([]);
    expect(ownsCrosshair(1)).toBe(true); // one chart: its own crosshair, as before G9
  });
});

describe('the time span', () => {
  it('the leading chart shows the others the same span', () => {
    // The active chart drives: noon of day 4 to noon of day 6, nights before 14:00 on chart 1.
    shareRange(0, { from: 4, to: 6 });
    expect(hour.shown).toEqual([{ from: 27.5, to: 41.5 }]);
    expect(day.shown).toEqual([]);
    shareRange(1, { from: 0, to: 6 }); // not the driver: ignored
    expect(day.shown).toEqual([]);

    setPointerChart(1); // the pointer alone does not lead the span
    shareRange(1, { from: 0, to: 6 });
    expect(day.shown).toEqual([]);
    moveChart(1); // a wheel or a drag on it: it leads
    shareRange(1, { from: 7, to: 13 }); // the middles of day 1's 14:00 and 20:00 bars
    expect(day.shown).toHaveLength(1);
    expect(day.shown[0]?.from).toBeCloseTo(0.5 + 14.5 / 24);
    expect(day.shown[0]?.to).toBeCloseTo(0.5 + 20.5 / 24);
    now += 300; // a moment after the last movement: the active chart leads again
    shareRange(1, { from: 0, to: 6 });
    expect(day.shown).toHaveLength(1);
  });

  it('keeps the span with one chart shown: a chart shown next takes it', () => {
    useWorkspaceStore.setState({ grid: '1x1' });
    shareRange(0, { from: 4, to: 6 });
    expect(hour.shown).toEqual([]);
    expect(sharedRange(1)).toBeNull();
    useWorkspaceStore.setState({ grid: '1x2' });
    expect(sharedRange(1)).toEqual({ from: 27.5, to: 41.5 });
    useWorkspaceStore.setState({ sync: { ...DEFAULT_SYNC, time: false } });
    expect(sharedRange(1)).toBeNull();
  });
});
