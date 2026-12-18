import { NO_PROFILES, profileWindows } from './volumeProfileLayer.ts';

// Three New York sessions of three hourly bars (14:30, 15:30, 16:30 UTC).
const DAY = 86_400;
const T0 = 1_767_623_400; // 2026-01-05 14:30 UTC
const TIMES = [0, 1, 2].flatMap((d) => [0, 1, 2].map((h) => T0 + d * DAY + h * 3600));

const R = { rows: 24, valueArea: 0.7 };

describe('profileWindows', () => {
  it('is the visible bars, clamped to the bars', () => {
    expect(
      profileWindows({ ...NO_PROFILES, visible: true }, TIMES, { from: -3.4, to: 4.6 }),
    ).toEqual([{ from: 0, to: 4, anchor: 'right', ...R }]);
    expect(profileWindows({ ...NO_PROFILES, visible: true }, TIMES, null)).toEqual([]);
    expect(profileWindows({ ...NO_PROFILES, visible: true }, [], { from: 0, to: 5 })).toEqual([]);
  });

  it('cuts the sessions by the exchange day, only those in view', () => {
    const view = { ...NO_PROFILES, sessions: 'America/New_York' };
    expect(profileWindows(view, TIMES, { from: 0, to: 8 })).toEqual([
      { from: 0, to: 2, anchor: 'span', ...R },
      { from: 3, to: 5, anchor: 'span', ...R },
      { from: 6, to: 8, anchor: 'span', ...R },
    ]);
    expect(profileWindows(view, TIMES, { from: 6.2, to: 20 })).toEqual([
      { from: 6, to: 8, anchor: 'span', ...R },
    ]);
    // The layer passes the day starts it keeps: the same windows.
    expect(profileWindows(view, TIMES, { from: 6.2, to: 20 }, [3, 6])).toEqual([
      { from: 6, to: 8, anchor: 'span', ...R },
    ]);
  });

  it("finds a drawing's bars by time, either way round, inclusive", () => {
    const fixed = [
      { from: TIMES[4] ?? 0, to: TIMES[1] ?? 0, rows: 40, valueArea: 0.8 },
      { from: (TIMES[8] ?? 0) + 1, to: (TIMES[8] ?? 0) + 100, ...R }, // past the last bar: none
    ];
    // Each drawing keeps its own rows and value area (DEF12).
    expect(profileWindows({ ...NO_PROFILES, fixed }, TIMES, { from: 0, to: 1 })).toEqual([
      { from: 1, to: 4, anchor: 'span', rows: 40, valueArea: 0.8 },
    ]);
  });
});
