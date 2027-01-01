import { useMemo, useState } from 'react';

import {
  calendarIcsUrl,
  EVENT_KINDS,
  useCalendar,
  type CalendarEvent,
  type EventKind,
} from '../api/calendar.ts';
import { errorText } from '../api/client.ts';
import { useWatchlists } from '../api/watchlists.ts';
import { formatDay } from '../components/calendar.ts';
import { localDate } from '../components/formatClock.ts';
import { format } from '../components/formatNumber.ts';
import { openOnChart } from '../components/openOnChart.ts';
import { PageHeader } from '../components/PageHeader.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { useNow } from '../components/useNow.ts';
import { useRowFocus } from '../components/useRowFocus.ts';
import planner from '../planner/Planner.module.css';
import { onPhone } from '../store/onPhone.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { ICS_MONTHS } from '../components/dateSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Calendar.module.css';
import {
  aroundToday,
  eventText,
  KIND_NAMES,
  monthsAhead,
  monthEnd,
  monthWeeks,
  shiftMonth,
  sourceText,
  unknownDays,
} from './events.ts';

/** The phone has two agendas (PH4): what was, the newest first, and what is ahead. */
type Mode = 'month' | 'agenda' | 'past' | 'ahead';
const ALL = '';
const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function monthName(month: string): string {
  const [y = '', m = '1'] = month.split('-');
  return `${MONTHS[Number(m) - 1] ?? ''} ${y}`;
}

/** The day's number or date, opening its page (WV6); of a day ahead, only its text. */
function DayLink({ day, today, text }: { day: string; today: string; text: string }) {
  if (day > today) return text;
  return (
    <button
      type="button"
      className={styles.link}
      aria-label={`Open the page of ${formatDay(day)}`}
      title="Open this day's page"
      onClick={() => {
        useUiStore.getState().openPage('day', day);
      }}
    >
      {text}
    </button>
  );
}

/** Two of a kind share a day: both exchanges' holidays, GDP and PCE (DH3). */
const eventKey = (e: CalendarEvent) => `${e.kind} ${e.symbol ?? e.source} ${e.title} ${e.date}`;

function EventButton({ event }: { event: CalendarEvent }) {
  const text = eventText(event);
  const source = sourceText(event);
  return (
    <button
      type="button"
      className={styles.event}
      data-kind={event.kind}
      title={`${text} · ${source} · Open on the chart`}
      aria-label={`${text} ${source}: open on the chart`}
      onClick={() => {
        openOnChart(event.symbol, event.date);
      }}
    >
      <span className={styles.text}>{text}</span> <span className={styles.source}>{source}</span>
    </button>
  );
}

/**
 * The calendar (LP1, ADR 0150): a month grid or an agenda of the exchanges' days off, the Bank of
 * Israel's decisions, the main US releases (DH3) and the watchlists' earnings, dividends and splits, each with its source;
 * today marked. Filters by kind and by watchlist. A click opens the event's symbol on the chart
 * at its day; a click on a day up to today opens its page (WV6). Information, not advice.
 */
export function CalendarPage({ className }: { className: string | undefined }) {
  const phone = onPhone(); // opens on what was (PH4), its filters folded (PH3)
  const zone = useDisplayTimeZone();
  const today = localDate(Math.floor(useNow(60_000).getTime() / 1000), zone);
  const [month, setMonth] = useState(today.slice(0, 7));
  const dates = useSettingsStore((s) => s.dates);
  const setSettings = useSettingsStore((s) => s.set);
  const [mode, setMode] = useState<Mode>(phone ? 'past' : 'month');
  // An event marker's click on the chart (LP2): its month.
  useRowFocus<string>((go) => (go.place === 'calendar' ? go.id : null), {
    onTake: (of) => {
      setMonth(of);
      setMode('month'); // the phone's agendas may not reach that event
    },
  });
  const [kinds, setKinds] = useState<ReadonlySet<EventKind>>(new Set(EVENT_KINDS));
  const [list, setList] = useState(ALL);
  const watchlists = useWatchlists().data ?? [];
  const chosen = watchlists.find((w) => w.name === list);
  const weeks = useMemo(() => monthWeeks(month), [month]);
  const first = weeks[0]?.[0] ?? `${month}-01`;
  const last = weeks.at(-1)?.at(-1) ?? `${month}-28`;
  // The phone's agendas are the months around today's, read as one: the same answer for both.
  const around = mode === 'past' || mode === 'ahead';
  const near = aroundToday(today);
  const query = useCalendar({
    start: around ? near.start : first,
    end: around ? near.end : last,
    symbols: chosen === undefined ? null : chosen.sections.flatMap((s) => s.symbols),
  });
  const events = useMemo(
    () => (query.data?.events ?? []).filter((e) => kinds.has(e.kind)),
    [query.data, kinds],
  );
  const byDay = useMemo(() => {
    const out = new Map<string, CalendarEvent[]>();
    for (const e of events) out.set(e.date, [...(out.get(e.date) ?? []), e]);
    return out;
  }, [events]);
  const days = [...byDay.keys()].filter((day) =>
    mode === 'past' ? day <= today : mode === 'ahead' ? day >= today : day.startsWith(month),
  );
  if (mode === 'past') days.reverse();
  const pending = query.data?.pending ?? [];
  const unknown = unknownDays(
    query.data?.known ?? {},
    mode === 'past' ? near.start : mode === 'ahead' ? today : `${month}-01`,
    mode === 'past' ? today : mode === 'ahead' ? near.end : monthEnd(month),
    kinds,
  );

  const actions = (
    <>
      {!around && (
        <>
          <button
            type="button"
            className={styles.step}
            aria-label="Previous month"
            onClick={() => {
              setMonth(shiftMonth(month, -1));
            }}
          >
            ‹
          </button>
          <span className={styles.month} aria-live="polite">
            {monthName(month)}
          </span>
          <button
            type="button"
            className={styles.step}
            aria-label="Next month"
            onClick={() => {
              setMonth(shiftMonth(month, 1));
            }}
          >
            ›
          </button>
          <button
            type="button"
            className={styles.today}
            onClick={() => {
              setMonth(today.slice(0, 7));
            }}
          >
            This month
          </button>
        </>
      )}
      <select
        data-edits=""
        className={styles.today}
        aria-label="Export ahead"
        value={dates.icsMonths}
        onChange={(event) => {
          const icsMonths = ICS_MONTHS.find((m) => String(m) === event.target.value);
          if (icsMonths !== undefined) setSettings({ dates: { ...dates, icsMonths } });
        }}
      >
        {ICS_MONTHS.map((m) => (
          <option key={m} value={m}>
            {m % 12 === 0
              ? `${format(m / 12, 'count')} year${m === 12 ? '' : 's'}`
              : `${format(m, 'count')} months`}
          </option>
        ))}
      </select>
      {kinds.size === 0 ? (
        // No kind ticked: the request would read "every kind", the opposite of the empty page.
        <button type="button" className={styles.today} disabled>
          Export .ics
        </button>
      ) : (
        <a
          data-edits=""
          className={styles.today}
          download="chartlab-calendar.ics"
          title="The events the filters show, from today to the months ahead chosen beside, for Google Calendar or Outlook"
          href={calendarIcsUrl({
            start: today,
            end: monthsAhead(today, dates.icsMonths),
            symbols: chosen === undefined ? null : chosen.sections.flatMap((s) => s.symbols),
            kinds: EVENT_KINDS.filter((k) => kinds.has(k)),
          })}
        >
          Export .ics
        </a>
      )}
      <SegmentedControl
        label="Calendar view"
        value={mode}
        onChange={setMode}
        options={
          phone
            ? [
                { value: 'past', label: 'Past' },
                { value: 'ahead', label: 'Ahead' },
                { value: 'month', label: 'Month' },
              ]
            : [
                { value: 'month', label: 'Month' },
                { value: 'agenda', label: 'Agenda' },
              ]
        }
      />
    </>
  );

  const filters = (
    <div className={styles.filters} role="group" aria-label="Calendar filters">
      <label className={styles.field}>
        Watchlist
        <select
          value={list}
          onChange={(e) => {
            setList(e.target.value);
          }}
        >
          <option value={ALL}>Every watchlist</option>
          {watchlists.map((w) => (
            <option key={w.name} value={w.name}>
              {w.name}
            </option>
          ))}
        </select>
      </label>
      {EVENT_KINDS.map((kind) => (
        <label key={kind} className={styles.check} data-kind={kind}>
          <input
            type="checkbox"
            checked={kinds.has(kind)}
            onChange={(e) => {
              const next = new Set(kinds);
              if (e.target.checked) next.add(kind);
              else next.delete(kind);
              setKinds(next);
            }}
          />
          {KIND_NAMES[kind]}
        </label>
      ))}
    </div>
  );

  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Calendar">
      <PageHeader title="Calendar" actions={actions} guide="guide-chart#the-calendar" />
      <div className={styles.page}>
        {phone ? (
          <details>
            <summary>Filters</summary>
            {filters}
          </details>
        ) : (
          filters
        )}
        {query.isError && (
          <p className={planner.error} role="alert">
            {errorText(query.error)}
          </p>
        )}
        {pending.length > 0 && (
          <p className={planner.note} role="status">
            Still reading the dividends, splits and earnings of {pending.map(symbolName).join(', ')}
            : they fill in by themselves.
          </p>
        )}
        {unknown !== null && <p className={planner.note}>{unknown}</p>}
        {mode === 'month' ? (
          <table className={styles.grid} aria-label={`${monthName(month)} events`}>
            <thead>
              <tr>
                {WEEKDAYS.map((d) => (
                  <th key={d} scope="col">
                    {d}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {weeks.map((week) => (
                <tr key={week[0]}>
                  {week.map((day) => (
                    <td
                      key={day}
                      data-other={day.startsWith(month) ? undefined : ''}
                      data-today={day === today ? '' : undefined}
                      aria-current={day === today ? 'date' : undefined}
                    >
                      <span className={styles.day}>
                        <DayLink
                          day={day}
                          today={today}
                          text={format(Number(day.slice(8)), 'count')}
                        />
                      </span>
                      {(byDay.get(day) ?? []).map((e) => (
                        <EventButton key={eventKey(e)} event={e} />
                      ))}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <ol
            className={styles.agenda}
            aria-label={
              mode === 'past'
                ? 'What was'
                : mode === 'ahead'
                  ? 'What is ahead'
                  : `${monthName(month)} agenda`
            }
          >
            {days.length === 0 && query.data !== undefined && (
              <li className={planner.note}>
                No events {around ? 'here' : 'this month'} with these filters.
              </li>
            )}
            {days.map((day) => (
              <li
                key={day}
                data-today={day === today ? '' : undefined}
                aria-current={day === today ? 'date' : undefined}
              >
                <h3 className={styles.agendaDay}>
                  <DayLink day={day} today={today} text={formatDay(day)} />
                  {day === today ? ' · Today' : ''}
                </h3>
                {(byDay.get(day) ?? []).map((e) => (
                  <EventButton key={eventKey(e)} event={e} />
                ))}
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}
