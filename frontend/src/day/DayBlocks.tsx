import type { ReactNode } from 'react';

import type { Day, LedgerDay } from '../api/day.ts';
import { useJournalDays } from '../api/journal.ts';
import { Badge } from '../components/Badge.tsx';
import { formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { DayNote } from '../components/DayNote.tsx';
import { EventTime } from '../components/EventTime.tsx';
import { localDate } from '../components/formatClock.ts';
import { amountsIn, format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { goToLink } from '../components/goToLink.ts';
import { OUTCOMES } from '../components/journalView.ts';
import { openOnChart } from '../components/openOnChart.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { eventText, unknownDays } from '../calendar/events.ts';
import { KIND_LABELS, money, unitsText } from '../portfolio/ledgerView.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Row } from '../today/Row.tsx';
import today from '../today/Today.module.css';
import styles from './Day.module.css';

/** The day's rows of the ledger, read apart from the rest of it. */
interface Transactions {
  /** Undefined: not read yet, or `failed`. */
  transactions: LedgerDay['transactions'] | undefined;
  failed: boolean;
}

const rText = (r: number | null) =>
  r === null ? '—' : `${format(r, 'number', { signed: true })}R`;
const openDecision = (id: string) => () => {
  useUiStore.getState().openRow({ place: 'journal', id });
};

/** What fired, or why nothing is shown: a quiet day, or one the notification centre let go. */
function Fired({ data }: { data: Day }) {
  const zone = useDisplayTimeZone();
  const from = data.kept_from === null ? null : localDate(data.kept_from, zone);
  if (data.fired.length > 0) {
    return (
      <ul className={today.rows}>
        {data.fired.map((m) => (
          <Row
            key={m.id}
            title={amountsIn(m.body || m.title)}
            go={() => {
              if (m.link) goToLink(m.link);
            }}
          >
            <span className={today.main}>{amountsIn(m.title)}</span>
            <EventTime time={m.created} />
          </Row>
        ))}
      </ul>
    );
  }
  return (
    <p className={styles.note}>
      {from !== null && from <= data.day
        ? 'Nothing fired.'
        : `Not kept: the notification centre ${from === null ? 'holds no message yet' : `begins on ${formatDay(from)}`}.`}
    </p>
  );
}

/** The day's transactions, the decisions as they were recorded, and the ones that ended on it. */
function Did({ data, transactions, failed }: { data: Day } & Transactions) {
  const known = transactions ?? [];
  if (transactions === undefined && !failed) return <Skeleton label="Reading the transactions…" />;
  const unread = failed && transactions === undefined && (
    <p className={styles.note}>The transactions could not be read.</p>
  );
  if (known.length + data.decisions.length + data.closed.length === 0) {
    // A day the arrows stop at can have one of another account, or of a Model.
    return (
      unread || (
        <p className={styles.note}>No transaction of the accounts shown, and no decision.</p>
      )
    );
  }
  return (
    <>
      {unread}
      <ul className={today.rows}>
        {known.map((t) => (
          <Row
            key={`t${String(t.id)}`}
            title="Open the portfolio's holdings"
            go={() => {
              useUiStore.getState().openPage('portfolio', 'holdings');
            }}
          >
            <span className={today.main}>
              {KIND_LABELS[t.kind]} {t.symbol ?? ''}
            </span>
            {t.units !== null && <span className={today.muted}>{unitsText(t.units)} units</span>}
            {t.amount !== null && <span>{money(t.amount, t.currency)}</span>}
          </Row>
        ))}
        {data.decisions.map((d) => (
          <Row
            key={d.id}
            title="Open this decision in the Trade plan"
            go={openDecision(d.id)}
            more={[d.note, ...d.added, ...(d.void === null ? [] : [`Voided: ${d.void}`])]
              .filter(Boolean)
              .map((text, i) => (
                <p key={i} className={styles.under} dir="auto">
                  {amountsIn(text)}
                </p>
              ))}
          >
            <span className={today.main}>
              Decision: {symbolName(d.symbol)} {d.side}
            </span>
            <Badge>{d.entered ? 'Entered' : 'Skipped'}</Badge>
            <span className={today.muted}>at your {format(d.confidence / 100, 'fraction')}</span>
          </Row>
        ))}
        {data.closed.map((d) => (
          <Row
            key={`c${d.id}`}
            title="Open this decision in the Trade plan"
            go={openDecision(d.id)}
          >
            <span className={today.main}>
              Ended: {symbolName(d.symbol)} {d.side}, {OUTCOMES[d.code as keyof typeof OUTCOMES]}
            </span>
            <Gain value={d.r} text={rText(d.r)} />
          </Row>
        ))}
      </ul>
    </>
  );
}

function Events({ data }: { data: Day }) {
  const session = data.markets.some((m) => m.name === 'New York' && m.open);
  const unknown = unknownDays(data.calendar_known, data.day, data.day);
  return (
    <>
      {data.calendar.length === 0 ? (
        <p className={styles.note}>No event in the calendar.</p>
      ) : (
        <ul className={today.rows}>
          {data.calendar.map((e) => (
            <Row
              key={`${e.kind}-${e.symbol ?? e.source}-${e.title}`}
              title="Open on the chart at this day"
              go={() => {
                openOnChart(e.symbol, e.date);
              }}
            >
              <span className={today.main}>{eventText(e)}</span>
            </Row>
          ))}
        </ul>
      )}
      {unknown !== null && <p className={styles.note}>{unknown}</p>}
      {data.headlines.length > 0 && (
        <>
          <h3 className={styles.sub}>Headlines</h3>
          <ul className={today.rows}>
            {data.headlines.map((h) => (
              <li key={h.id} className={styles.headline}>
                <a href={h.url} target="_blank" rel="noopener noreferrer" dir="auto">
                  {h.headline}
                </a>{' '}
                <span className={today.muted}>
                  {h.symbols.map(symbolName).join(', ')}, {h.source}, <EventTime time={h.time} />
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
      <p className={styles.note}>
        {session
          ? 'Headlines of what you held and of the largest moves, from the close before to this one: one after the close is of the next session.'
          : 'New York had no session: its headlines are in the next one’s day.'}
        {data.no_headlines.length > 0 &&
          ` Not downloaded for this day: ${data.no_headlines.map(symbolName).join(', ')}.`}
      </p>
    </>
  );
}

function Note({ day }: { day: string }) {
  const zone = useDisplayTimeZone();
  const days = useJournalDays();
  const note = days.data?.find((n) => n.day === day);
  const written = note?.text ? localDate(Date.parse(note.updated_at) / 1000, zone) : day;
  return (
    <>
      <DayNote key={day} day={day} note={note} focus={0} />
      {written > day && <p className={styles.note}>Last written on {formatDay(written)}.</p>}
    </>
  );
}

/** What the app has of the day beside the portfolio and the market (WV6), always in one order. */
export function DayBlocks({ data, transactions, failed }: { data: Day } & Transactions) {
  const count = (title: string, n: number) =>
    n === 0 ? title : `${title} · ${format(n, 'count')}`;
  const did = (transactions?.length ?? 0) + data.decisions.length + data.closed.length;
  const cards: [title: string, body: ReactNode][] = [
    [count('What fired', data.fired.length), <Fired key="fired" data={data} />],
    [
      count('What you did', did),
      <Did key="did" data={data} transactions={transactions} failed={failed} />,
    ],
    ['Events and headlines', <Events key="events" data={data} />],
    ['Your note', <Note key="note" day={data.day} />],
  ];
  return cards.map(([title, body], i) => (
    <Card key={i} title={title} className={today.block}>
      {body}
    </Card>
  ));
}
