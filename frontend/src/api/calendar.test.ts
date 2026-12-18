import { calendarIcsUrl } from './calendar.ts';

describe('calendarIcsUrl (SA1)', () => {
  it('asks the .ics file with the window, the symbols and the kinds shown', () => {
    expect(
      calendarIcsUrl({
        start: '2026-12-18',
        end: '2027-12-18',
        symbols: ['AAPL', 'TEVA.TA'],
        kinds: ['earnings', 'boi_rate'],
      }),
    ).toBe(
      '/api/calendar.ics?start=2026-12-18&end=2027-12-18&symbols=AAPL%2CTEVA.TA&kinds=earnings&kinds=boi_rate',
    );
    expect(calendarIcsUrl({ start: '2026-12-18', end: '2027-12-18', symbols: null })).toBe(
      '/api/calendar.ics?start=2026-12-18&end=2027-12-18',
    );
  });
});
