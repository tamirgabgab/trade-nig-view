import { useMemo } from 'react';

import { usePaperFills, type PaperFill } from '../api/accounts.ts';
import { isIntraday, type Bar, type Interval } from '../api/bars.ts';
import { useCalendar, type CalendarEvent, type EventKind } from '../api/calendar.ts';
import { useJournal, type JournalEntry } from '../api/journal.ts';
import { useLedgerChart, type LedgerChart } from '../api/ledger.ts';
import { placeMarks, type CostLine, type EventMark, type MarkAt } from '../chart/eventMarks.ts';
import { localDate } from './formatClock.ts';
import { useNow } from './useNow.ts';
import type { ChartMarks } from '../store/chartDefaults.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/** The calendar's events a chart marks (LP2), with their letter and colour; a holiday has no bar. */
const LOOK: Partial<
  Record<EventKind, { key: keyof ChartMarks; text: string; tone: EventMark['tone'] }>
> = {
  earnings: { key: 'earnings', text: 'E', tone: 'line' },
  dividend: { key: 'dividends', text: 'D', tone: 'compare2' },
  split: { key: 'splits', text: 'S', tone: 'warning' },
  early_close: { key: 'halfDays', text: 'H', tone: 'textMuted' },
};

/** Groups the Object tree can hide (LP2): each one's marks drop from the chart while hidden. */
export type MarkGroup = 'events' | 'journal' | 'paper' | 'real';

const DAY_S = 86_400;
/** A symbol without a zone in the universe: the US exchanges'. */
export const DEFAULT_EXCHANGE_ZONE = 'America/New_York';
const utcDay = (seconds: number) => new Date(seconds * 1000).toISOString().slice(0, 10);

/** A fill's time: an instant on intraday bars; a daily one's bar is its day (its time is the
 *  day's midnight UTC, which the exchange's zone would read as the day before). */
function fillAt(seconds: number, interval: string | null | undefined): MarkAt {
  return interval !== null && interval !== undefined && isIntraday(interval as Interval)
    ? { seconds }
    : { day: utcDay(seconds), edge: 'first' };
}

interface Candidate {
  at: MarkAt;
  mark: Omit<EventMark, 'index'>;
}

function eventCandidates(events: readonly CalendarEvent[], marks: ChartMarks): Candidate[] {
  return events.flatMap((e) => {
    const look = LOOK[e.kind];
    if (look === undefined || !marks[look.key]) return [];
    const last = e.kind === 'early_close' || e.when === 'after_close';
    return [
      {
        at: { day: e.date, edge: last ? 'last' : 'first' },
        mark: {
          id: `event:${e.kind}:${e.symbol ?? ''}:${e.date}`,
          position: 'aboveBar',
          shape: 'circle',
          tone: look.tone,
          text: look.text,
        },
      },
    ];
  });
}

const outcomeTone = (r: number | null | undefined): EventMark['tone'] =>
  r === null || r === undefined ? 'line' : r > 0 ? 'up' : 'down';

function journalCandidates(entries: readonly JournalEntry[], symbol: string): Candidate[] {
  return entries.flatMap((e) => {
    const o = e.outcome;
    const d = e.decision;
    if (e.void !== null || d.symbol !== symbol || o === null) return [];
    const tone = outcomeTone(o.r);
    const out: Candidate[] = [];
    if (o.fill_time !== null && o.fill_price !== null) {
      out.push({
        at: fillAt(o.fill_time, d.interval),
        mark: {
          id: `journal:${e.id}:fill`,
          position: 'atPriceMiddle',
          shape: d.side === 'long' ? 'arrowUp' : 'arrowDown',
          tone,
          price: o.fill_price,
        },
      });
    }
    if (o.exit_time !== null && o.exit_price !== null) {
      out.push({
        at: fillAt(o.exit_time, d.interval),
        mark: { id: `journal:${e.id}:exit`, position: 'atPriceMiddle', shape: 'square', tone,
                price: o.exit_price }, // prettier-ignore
      });
    }
    return out;
  });
}

function paperCandidates(fills: readonly PaperFill[]): Candidate[] {
  return fills.map((f) => ({
    at: fillAt(f.time, f.interval),
    mark: {
      id: `paper:${f.account}:${String(f.seq)}`,
      position: 'atPriceMiddle',
      shape: f.action === 'exit' ? 'square' : f.side > 0 ? 'arrowUp' : 'arrowDown',
      tone: f.action === 'exit' ? (f.win === null ? 'line' : f.win ? 'up' : 'down') : 'line',
      price: f.price,
    },
  }));
}

/** The real accounts' buys (an arrow up) and sells (down) at their price, on the day's bar
 *  (XY16). */
function realCandidates(accounts: LedgerChart['accounts']): Candidate[] {
  return accounts.flatMap((a) =>
    a.trades.map((t, i) => ({
      at: { day: t.day, edge: 'first' as const },
      mark: {
        id: `real:${String(a.account_id)}:${String(i)}`,
        position: 'atPriceMiddle' as const,
        shape: t.side === 'buy' ? ('arrowUp' as const) : ('arrowDown' as const),
        tone: t.side === 'buy' ? ('up' as const) : ('down' as const),
        price: t.price,
      },
    })),
  );
}

/** Days from `today` to `day` (both 'YYYY-MM-DD'). */
export function daysUntil(day: string, today: string): number {
  return Math.round(
    (Date.parse(`${day}T00:00:00Z`) - Date.parse(`${today}T00:00:00Z`)) / (DAY_S * 1000),
  );
}

/** Where a marker's click goes: its row (the journal's decision, a paper account's journal row)
 *  or the calendar's month. */
export function openMark(id: string): void {
  const [kind = '', ...rest] = id.split(':');
  const ui = useUiStore.getState();
  if (kind === 'journal') ui.openRow({ place: 'journal', id: rest[0] ?? '' });
  else if (kind === 'paper') {
    const row = Number(rest.pop());
    ui.openRow({ place: 'account', id: rest.join(':'), row });
  } else if (kind === 'event')
    ui.openRow({ place: 'calendar', id: (rest.at(-1) ?? '').slice(0, 7) });
}

/**
 * The chart's markers (LP2, ADR 0150): the calendar's events of `symbol` (E, D, S, H) and your
 * trades in it (the journal's fills and exits; the paper accounts' with their toggle; the real
 * accounts' buys and sells, and each one's average cost as `costs`, XY16), each on the
 * bar that holds its time (`placeMarks`), as Settings › Chart and the Object tree say. `next` is
 * the first event past the last bar (it has no bar yet): the legend's chip, counted from `today`,
 * the exchange's day (an event's date is one), never the display's.
 */
export function useChartMarks({
  symbol,
  interval,
  bars,
  adjusted = true,
  zone,
  hidden,
  enabled,
}: {
  symbol: string;
  interval: Interval;
  bars: readonly Bar[];
  /** The bars are dividend-adjusted (ADJ): the real trades are drawn on them as such. */
  adjusted?: boolean;
  /** The symbol's exchange zone: an instant's exchange day on daily bars. */
  zone: string;
  hidden: ReadonlySet<MarkGroup>;
  enabled: boolean;
}): { marks: EventMark[]; costs: CostLine[]; next: CalendarEvent | null; today: string } {
  const today = localDate(Math.floor(useNow(60_000).getTime() / 1000), zone);
  const marks = useSettingsStore((s) => s.chart.marks);
  const anyEvent = marks.earnings || marks.dividends || marks.splits || marks.halfDays;
  // The end of the year after next (not today's day two years on: Feb 29 has none).
  const end = `${String(Number(today.slice(0, 4)) + 2)}-12-31`;
  const calendar = useCalendar(
    {
      start: '1990-01-01',
      end,
      symbols: [symbol],
      kinds: ['earnings', 'dividend', 'split', 'early_close'],
    },
    enabled && anyEvent && !hidden.has('events'),
  );
  const journal = useJournal(enabled && marks.journal && !hidden.has('journal'));
  const paper = usePaperFills(symbol, enabled && marks.paper && !hidden.has('paper'));
  const amountsHidden = useSettingsStore((s) => s.privacy.hide_amounts);
  const realOn = marks.ledger && !hidden.has('real');
  const real = useLedgerChart(symbol, adjusted, enabled && realOn);

  return useMemo(() => {
    const events = hidden.has('events') ? [] : (calendar.data?.events ?? []);
    const shown = realOn
      ? (real.data?.accounts ?? []).filter((a) => !marks.ledgerOff.includes(a.account_id))
      : [];
    // The axis would say the average cost, an amount of the user's.
    const costs = shown.flatMap((a) =>
      a.average_cost === null || amountsHidden
        ? []
        : [{ price: a.average_cost, title: `${a.name} cost` }],
    );
    const candidates = [
      ...eventCandidates(events, marks),
      ...(marks.journal && !hidden.has('journal')
        ? journalCandidates(journal.data?.entries ?? [], symbol)
        : []),
      ...(marks.paper && !hidden.has('paper') ? paperCandidates(paper.data ?? []) : []),
      ...realCandidates(shown),
    ];
    const times = bars.map((b) => b.time);
    const placed = placeMarks(
      times,
      interval,
      zone,
      candidates.map((c) => c.at),
    );
    const out = candidates.flatMap((c, k) => {
      const index = placed[k];
      return index === null || index === undefined ? [] : [{ ...c.mark, index }];
    });
    const last = times.at(-1);
    const lastDay = last === undefined ? today : localDate(last, zone);
    const next = events.find((e) => {
      const look = LOOK[e.kind];
      return look !== undefined && marks[look.key] && e.date > lastDay && e.date >= today;
    });
    return { marks: out, costs, next: next ?? null, today };
  }, [
    calendar.data,
    journal.data,
    paper.data,
    real.data,
    realOn,
    amountsHidden,
    marks,
    hidden,
    bars,
    interval,
    zone,
    symbol,
    today,
  ]);
}
