import {
  EVENT_KINDS,
  type CalendarEvent,
  type CalendarResponse,
  type EventKind,
} from '../api/calendar.ts';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';

/** The calendar's words for each kind (filters, the legend). */
export const KIND_NAMES: Record<EventKind, string> = {
  earnings: 'Earnings',
  dividend: 'Dividends',
  split: 'Splits',
  early_close: 'Half days',
  holiday: 'Holidays',
  boi_rate: 'BoI decisions',
  us_macro: 'US macro',
  tax_date: 'Tax dates',
};

const WHEN: Record<string, string> = {
  before_open: ', before the open',
  after_close: ', after the close',
};

/** A split's shares: "4-for-1", or a reverse one's "1-for-10". */
export function splitText(ratio: number): string {
  const n = ratio >= 1 ? ratio : 1 / ratio;
  const text = format(n, Number.isInteger(Math.round(n * 1e6) / 1e6) ? 'count' : 'ratio');
  return ratio >= 1 ? `${text}-for-1` : `1-for-${text}`;
}

/** One line of an event, its numbers through `format` and its dates as Settings › Dates say. */
export function eventText(e: CalendarEvent): string {
  const who = e.symbol ?? '';
  switch (e.kind) {
    case 'holiday': {
      const closed = e.source === 'tase' ? 'Tel Aviv closed' : 'Market closed';
      return e.title === 'Market closed' ? closed : `${closed}: ${e.title}`;
    }
    case 'early_close':
      return `${e.source === 'tase' ? 'Tel Aviv, early' : 'Early'} close at ${e.time ?? '—'}`;
    case 'earnings':
      return `${who} earnings${WHEN[e.when ?? ''] ?? ''}`;
    case 'dividend': {
      const amount = format(e.amount, 'money', { currency: '$', yours: false });
      const pays = e.pay_date == null ? '' : `, pays ${formatDay(e.pay_date)}`;
      return `${who} dividend ${amount}${pays}`;
    }
    case 'split':
      return `${who} ${e.title.toLowerCase()} ${e.ratio == null ? '' : splitText(e.ratio)}`.trim();
    case 'boi_rate':
      return `Bank of Israel rate decision, ${e.time ?? '16:00'}`;
    case 'us_macro':
      return `${e.title}, ${e.time ?? '—'} NY`;
    case 'tax_date':
      return e.title;
  }
}

/** Where an event comes from, as each event says it. */
export function sourceText(e: CalendarEvent): string {
  // A published schedule may move after it was read.
  const read = e.read_on == null ? '' : `, read ${formatDay(e.read_on)}`;
  switch (e.source) {
    case 'nyse':
      return 'NYSE calendar';
    case 'tase':
      return 'Tel Aviv calendar';
    case 'fed':
      return `Fed${read}, may move`;
    case 'bls':
      return `BLS${read}, may move`;
    case 'bea':
      return `BEA${read}, may move`;
    case 'user':
      return 'Your date';
    case 'yahoo':
      return `Yahoo, unofficial, may move${e.estimated ? ', estimated' : ''}`;
    case 'alpaca':
      return 'Alpaca';
    case 'boi':
      return 'Bank of Israel';
    case 'law':
      return 'Income Tax Ordinance, section 91(d)';
  }
}

const pad = (n: number) => String(n).padStart(2, '0');
const iso = (d: Date) =>
  `${String(d.getUTCFullYear())}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`;

/** 'YYYY-MM' moved by `by` months. */
export function shiftMonth(month: string, by: number): string {
  const [y = 1970, m = 1] = month.split('-').map(Number);
  return iso(new Date(Date.UTC(y, m - 1 + by, 1))).slice(0, 7);
}

/** The last day of `month` ('YYYY-MM'). */
export const monthEnd = (month: string) =>
  iso(new Date(Date.parse(`${shiftMonth(month, 1)}-01`) - 86_400_000));

/** The months around today's, which the phone's agendas show (PH4). */
export const aroundToday = (today: string) => ({
  start: `${shiftMonth(today.slice(0, 7), -1)}-01`,
  end: monthEnd(shiftMonth(today.slice(0, 7), 1)),
});

/** The day `months` after `day` ('YYYY-MM-DD'): the 28th at most, so no month is short of it. */
export function monthsAhead(day: string, months: number): string {
  return `${shiftMonth(day.slice(0, 7), months)}-${String(Math.min(Number(day.slice(8)), 28)).padStart(2, '0')}`;
}

/** The weeks (Monday first) that show `month` ('YYYY-MM'): whole weeks, days of the months
 *  around it included, each 'YYYY-MM-DD'. */
export function monthWeeks(month: string): string[][] {
  const [y = 1970, m = 1] = month.split('-').map(Number);
  const first = new Date(Date.UTC(y, m - 1, 1));
  const start = new Date(first);
  start.setUTCDate(1 - ((first.getUTCDay() + 6) % 7));
  const weeks: string[][] = [];
  const day = new Date(start);
  do {
    const week: string[] = [];
    for (let i = 0; i < 7; i += 1) {
      week.push(iso(day));
      day.setUTCDate(day.getUTCDate() + 1);
    }
    weeks.push(week);
  } while (iso(day).slice(0, 7) === month);
  return weeks;
}

/** What the calendar does not know of the days `first` to `last`: the kinds whose dates begin after
 *  or end before some of them. */
export function unknownDays(
  known: CalendarResponse['known'],
  first: string,
  last: string,
  kinds: ReadonlySet<EventKind> = new Set(EVENT_KINDS),
): string | null {
  const short = EVENT_KINDS.flatMap((kind) => {
    const days = known[kind];
    return days !== undefined && kinds.has(kind) && (first < days.start || last > days.end)
      ? [`${KIND_NAMES[kind]}: known from ${formatDay(days.start)} to ${formatDay(days.end)}`]
      : [];
  });
  return short.length === 0 ? null : `${short.join('; ')}. A day outside says nothing of them.`;
}
