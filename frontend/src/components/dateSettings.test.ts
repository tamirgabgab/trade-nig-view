import { addDays, datesIn, dayPattern, formatDay, monthCells, weekdays } from './calendar.ts';
import {
  DATE_DEFAULTS,
  DATE_FORMATS,
  formatHms,
  relativeTime,
  sanitizeDates,
  setDateSettings,
  type DateSettings,
} from './dateSettings.ts';
import { formatMonth, maskDay, monthPattern, parseDay, parseMonth } from './dateText.ts';
import {
  chartTickLabel,
  chartTimeLabel,
  formatBarTime,
  formatClock,
  formatEventTime,
} from './formatClock.ts';

const use = (patch: Partial<DateSettings>) => {
  setDateSettings({ ...DATE_DEFAULTS, ...patch });
};

afterEach(() => {
  setDateSettings(DATE_DEFAULTS);
});

/** Fri 20 Nov 2026 14:30:05 UTC. */
const AT = Date.UTC(2026, 10, 20, 14, 30, 5) / 1000;

describe('Settings › Dates & time (DEF2)', () => {
  it('keeps only well-formed settings', () => {
    expect(sanitizeDates(null)).toEqual(DATE_DEFAULTS);
    expect(
      sanitizeDates({ format: 'iso', clock: '13h', weekStart: 'monday', relative: 'yes' }),
    ).toEqual({ ...DATE_DEFAULTS, format: 'iso', weekStart: 'monday' });
  });

  it('writes a day, a month and its pattern in each format', () => {
    const cases = [
      ['dmy', '20/11/2026', '11/2026', 'DD/MM/YYYY', 'MM/YYYY'],
      ['iso', '2026-11-20', '2026-11', 'YYYY-MM-DD', 'YYYY-MM'],
      ['mdy', '11/20/2026', '11/2026', 'MM/DD/YYYY', 'MM/YYYY'],
      ['named', '20 Nov 2026', 'Nov 2026', 'D Mon YYYY', 'Mon YYYY'],
    ] as const;
    for (const [format, day, month, dayText, monthText] of cases) {
      use({ format });
      expect(formatDay('2026-11-20')).toBe(day);
      expect(formatMonth('2026-11')).toBe(month);
      expect(dayPattern()).toBe(dayText);
      expect(monthPattern()).toBe(monthText);
      expect(datesIn('from 2026-11-20 on')).toBe(`from ${day} on`);
      expect(parseMonth(month)).toBe('2026-11');
    }
  });

  it('reads back every day it writes, in every format (property over 4 years)', () => {
    for (const format of DATE_FORMATS) {
      use({ format });
      for (let day = '2023-01-01'; day < '2027-01-01'; day = addDays(day, 1)) {
        expect(parseDay(formatDay(day)), `${format} ${day}`).toBe(day);
      }
    }
  });

  it('reads a typed day by the format, ISO always', () => {
    use({ format: 'mdy' });
    expect(parseDay('11/20/2026')).toBe('2026-11-20');
    expect(parseDay('20/11/2026')).toBeNull();
    expect(parseDay('2026-11-20')).toBe('2026-11-20');
    use({ format: 'iso' });
    expect(parseDay('20261120')).toBe('2026-11-20');
    expect(parseDay('20/11/2026')).toBeNull();
    expect(maskDay('2026', '202')).toBe('2026-');
    expect(maskDay('2026-11', '2026-1')).toBe('2026-11-');
    expect(maskDay('20261120', '')).toBe('2026-11-20');
    use({ format: 'dmy' });
    expect(parseDay('20 november 2026')).toBe('2026-11-20');
    expect(maskDay('20', '2')).toBe('20/');
  });

  it('starts the week on Sunday or Monday', () => {
    expect(weekdays()[0]).toBe('Su');
    // November 2026 starts on a Sunday.
    expect(monthCells(2026, 11)[0]).toBe('2026-11-01');
    use({ weekStart: 'monday' });
    expect(weekdays()[0]).toBe('Mo');
    expect(weekdays()).toHaveLength(7);
    const cells = monthCells(2026, 11);
    expect(cells.slice(0, 7)).toEqual([null, null, null, null, null, null, '2026-11-01']);
    expect(cells.at(-1)).toBe('2026-11-30');
  });

  it('writes a time of day on a 24- or 12-hour clock', () => {
    expect(formatHms(0, 5, null)).toBe('00:05');
    use({ clock: '12h' });
    expect(formatHms(0, 5, null)).toBe('12:05 AM');
    expect(formatHms(12, 0, 7)).toBe('12:00:07 PM');
    expect(formatHms(16, 30, null)).toBe('4:30 PM');
    expect(formatClock(new Date(AT * 1000), 'UTC')).toBe('2:30:05 PM UTC+0');
    expect(formatBarTime(AT - 5, 'UTC')).toBe('20/11/2026 2:30 PM');
  });

  it('drops the clock’s seconds when told, but never a second bar’s', () => {
    use({ seconds: 'none' });
    expect(formatClock(new Date(AT * 1000), 'UTC')).toBe('14:30 UTC+0');
    expect(formatBarTime(AT, 'UTC')).toBe('20/11/2026 14:30:05');
  });

  it('writes an event’s time with seconds only when told, relative up to a week', () => {
    expect(formatEventTime(AT, 'UTC', AT + 120)).toBe('20/11/2026 14:30:05');
    expect(formatEventTime(AT - 5, 'UTC', AT + 120)).toBe('20/11/2026 14:30');
    use({ seconds: 'none' });
    expect(formatEventTime(AT, 'UTC', AT + 120)).toBe('20/11/2026 14:30');
    use({ seconds: 'everywhere', clock: '12h' });
    expect(formatEventTime(AT - 5, 'UTC', AT)).toBe('20/11/2026 2:30:00 PM');
    use({ relative: true });
    expect(formatEventTime(AT, 'UTC', AT + 180)).toBe('3 min ago');
    expect(formatEventTime(AT, 'UTC', AT + 8 * 86_400)).toBe('20/11/2026 14:30:05');
  });

  it('counts relative times', () => {
    expect(relativeTime(100, 130)).toBe('just now');
    expect(relativeTime(0, 3599)).toBe('59 min ago');
    expect(relativeTime(0, 7200)).toBe('2 h ago');
    expect(relativeTime(0, 86_400)).toBe('1 day ago');
    expect(relativeTime(0, 6 * 86_400 + 1)).toBe('6 days ago');
    expect(relativeTime(0, 7 * 86_400)).toBeNull();
    expect(relativeTime(10, 0)).toBeNull();
  });

  it('labels the chart’s crosshair and its time-of-day ticks', () => {
    expect(chartTimeLabel('2026-11-20')).toBe('20/11/2026');
    expect(chartTimeLabel({ year: 2026, month: 11, day: 20 })).toBe('20/11/2026');
    expect(chartTimeLabel(AT - 5)).toBe('20/11/2026 14:30');
    expect(chartTimeLabel(AT)).toBe('20/11/2026 14:30:05');
    expect(chartTickLabel(AT, false, false)).toBeNull();
    expect(chartTickLabel('2026-11-20', true, false)).toBeNull();
    use({ clock: '12h', format: 'iso' });
    expect(chartTickLabel(AT, true, true)).toBe('2:30:05 PM');
    expect(chartTimeLabel(AT - 5)).toBe('2026-11-20 2:30 PM');
  });
});
