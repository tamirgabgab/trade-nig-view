import { historyDepth } from './historyDepth.ts';

const NY = 'America/New_York';
const OCT_1_1330_UTC = Date.UTC(2026, 9, 1, 13, 30) / 1000;

describe('historyDepth', () => {
  it('gives the first date, the days covered and the provider window', () => {
    const last = OCT_1_1330_UTC + 56 * 86_400;
    expect(historyDepth('5m', OCT_1_1330_UTC, 60, last, NY)).toBe(
      '5m data since 01/10/2026 (56 days); the provider keeps ~60 days',
    );
  });

  it('says one day, and no data before the first bar', () => {
    expect(historyDepth('1m', OCT_1_1330_UTC, 30, OCT_1_1330_UTC + 600, NY)).toContain('(1 day)');
    expect(historyDepth('1m', null, 30, undefined, NY)).toBe(
      '1m: no data yet; the provider keeps ~30 days',
    );
  });

  it('leaves out the provider window when there is none (offline fixtures)', () => {
    const last = OCT_1_1330_UTC + 2 * 86_400;
    expect(historyDepth('1h', OCT_1_1330_UTC, null, last, NY)).toBe(
      '1h data since 01/10/2026 (2 days)',
    );
  });

  it('says an Alpaca series is SIP and loads older bars on scrolling back', () => {
    const last = OCT_1_1330_UTC + 2 * 86_400;
    expect(historyDepth('1m', OCT_1_1330_UTC, null, last, NY, 'alpaca')).toBe(
      '1m data since 01/10/2026 (2 days); Alpaca SIP, older bars load as you scroll back (to 2016)',
    );
    // A coin's (E5): Alpaca's crypto feed, from 2021.
    expect(historyDepth('1m', OCT_1_1330_UTC, null, last, NY, 'alpaca', 'crypto')).toContain(
      '; Alpaca crypto, older bars load as you scroll back (to 2021)',
    );
  });

  it('uses the display time zone for the date', () => {
    const lateEvening = Date.UTC(2026, 9, 2, 2, 0) / 1000; // 22:00 on Oct 1 in New York
    expect(historyDepth('1m', lateEvening, 30, lateEvening + 86_400, NY)).toContain('01/10/2026');
  });

  it('writes the days through the number format (DT16)', () => {
    const last = OCT_1_1330_UTC + 3800 * 86_400;
    expect(historyDepth('1h', OCT_1_1330_UTC, null, last, NY)).toContain('(3,800 days)');
  });
});
