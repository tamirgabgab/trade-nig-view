import { describe, expect, it } from 'vitest';

import type { CalendarEvent } from '../api/calendar.ts';
import { eventText, monthWeeks, shiftMonth, sourceText, splitText, monthsAhead } from './events.ts';

const event = (over: Partial<CalendarEvent>): CalendarEvent => ({
  date: '2026-11-10',
  kind: 'dividend',
  symbol: 'AAPL',
  title: 'Dividend',
  source: 'alpaca',
  unofficial: false,
  estimated: false,
  ...over,
});

describe('monthWeeks', () => {
  it('shows whole weeks from Monday, the days around the month included', () => {
    const weeks = monthWeeks('2026-11');
    expect(weeks[0]?.[0]).toBe('2026-10-26');
    expect(weeks.at(-1)?.at(-1)).toBe('2026-12-06');
    expect(weeks.every((w) => w.length === 7)).toBe(true);
    expect(weeks.flat()).toContain('2026-11-30');
  });
  it('ends with the week of the last day', () => {
    // February 2027 starts on a Monday and ends on a Sunday: four weeks.
    expect(monthWeeks('2027-02')).toHaveLength(4);
  });
});

describe('shiftMonth', () => {
  it('crosses the year', () => {
    expect(shiftMonth('2026-12', 1)).toBe('2027-01');
    expect(shiftMonth('2027-01', -1)).toBe('2026-12');
  });
});

describe('eventText', () => {
  it('writes a dividend with its amount and pay date', () => {
    expect(eventText(event({ amount: 0.26, pay_date: '2026-11-13' }))).toBe(
      'AAPL dividend $0.26, pays 13/11/2026',
    );
  });
  it('writes splits both ways', () => {
    expect(splitText(4)).toBe('4-for-1');
    expect(splitText(0.1)).toBe('1-for-10');
    expect(splitText(1.5)).toBe('1.50-for-1');
    expect(eventText(event({ kind: 'split', title: 'Reverse split', ratio: 0.1 }))).toBe(
      'AAPL reverse split 1-for-10',
    );
  });
  it("writes a half-year's tax date as the law's (RM3)", () => {
    const due = event({ kind: 'tax_date', symbol: null, title: 'Half-year report', source: 'law' });
    expect(eventText(due)).toBe('Half-year report');
    expect(sourceText(due)).toBe('Income Tax Ordinance, section 91(d)');
  });
  it('writes earnings with their time of day, and the market days', () => {
    expect(eventText(event({ kind: 'earnings', when: 'after_close' }))).toBe(
      'AAPL earnings, after the close',
    );
    expect(eventText(event({ kind: 'holiday', symbol: null, title: 'Thanksgiving' }))).toBe(
      'Market closed: Thanksgiving',
    );
    expect(eventText(event({ kind: 'early_close', symbol: null, time: '13:00' }))).toBe(
      'Early close at 13:00',
    );
  });
});

describe('sourceText', () => {
  it("marks Yahoo's dates unofficial, and estimated when Yahoo says so", () => {
    expect(sourceText(event({ source: 'yahoo', estimated: true }))).toBe(
      'Yahoo, unofficial, may move, estimated',
    );
    expect(sourceText(event({ source: 'user' }))).toBe('Your date');
  });
});

describe('monthsAhead', () => {
  it('is the same day months on, the 28th at most', () => {
    expect(monthsAhead('2026-12-18', 12)).toBe('2027-12-18');
    expect(monthsAhead('2028-02-29', 12)).toBe('2029-02-28');
    expect(monthsAhead('2026-01-31', 12)).toBe('2027-01-28');
    expect(monthsAhead('2026-11-30', 3)).toBe('2027-02-28');
  });
});
