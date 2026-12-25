import type { ReactNode } from 'react';

import type { Day } from '../api/day.ts';
import { formatDay } from '../components/calendar.ts';
import { EventTime } from '../components/EventTime.tsx';
import { amountsIn, format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { OUTCOMES } from '../components/journalView.ts';
import { symbolName } from '../components/symbolName.ts';
import { useUiStore } from '../store/uiStore.ts';
import { fillName } from '../today/fillName.ts';
import { Row } from '../today/Row.tsx';
import today from '../today/Today.module.css';
import styles from './Day.module.css';

function Folded({ title, count, children }: { title: string; count: number; children: ReactNode }) {
  if (count === 0) return null;
  return (
    <details className={styles.fold}>
      <summary>
        {title} · {format(count, 'count')}
      </summary>
      {children}
    </details>
  );
}

const laterText = (x: Day['later'][number]) =>
  x.kind === 'outcome'
    ? OUTCOMES[x.code as keyof typeof OUTCOMES]
    : `${x.kind === 'void' ? 'Voided' : 'Note'}: ${amountsIn(x.text)}`;

/** The day's two folded parts (WV6), at its end and closed at first: the paper accounts' trades,
 *  and what was known only on a later day. */
export function DayFolds({ data }: { data: Day }) {
  return (
    <>
      <Folded
        title="Paper accounts’ trades"
        count={data.accounts.reduce((n, a) => n + a.fills.length, 0)}
      >
        <ul className={today.rows}>
          {data.accounts.flatMap((a) =>
            a.fills.map((f) => (
              <Row
                key={`${a.id}-${String(f.seq)}`}
                title={`Open ${a.name} at this fill`}
                go={() => {
                  useUiStore.getState().openRow({ place: 'account', id: a.id, row: f.seq });
                }}
              >
                <span className={today.main}>
                  {a.name}: {fillName(f)} {symbolName(f.symbol ?? '')}
                </span>
                <span>{format(f.price, 'price')}</span>
                <EventTime time={f.time} />
              </Row>
            )),
          )}
        </ul>
      </Folded>
      <Folded title="Known later" count={data.later.length}>
        <p className={styles.note}>
          Nobody knew this on the day: how its decisions ended, and what you wrote on them after it.
        </p>
        <ul className={today.rows}>
          {data.later.map((x, i) => (
            <Row
              key={i}
              title="Open this decision in the Trade plan"
              go={() => {
                useUiStore.getState().openRow({ place: 'journal', id: x.id });
              }}
            >
              <span>{formatDay(x.day)}</span>
              <span className={today.main} dir="auto">
                {symbolName(x.symbol)}, {laterText(x)}
              </span>
              {x.r !== null && (
                <Gain value={x.r} text={`${format(x.r, 'number', { signed: true })}R`} />
              )}
            </Row>
          ))}
        </ul>
      </Folded>
    </>
  );
}
