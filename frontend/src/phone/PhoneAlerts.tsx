import { useState, type ReactNode } from 'react';

import { useAlerts, type Alert } from '../api/alerts.ts';
import { alertStatus, watching } from '../components/alertText.ts';
import { Button } from '../components/Button.tsx';
import { EventTime } from '../components/EventTime.tsx';
import { FiringFacts } from '../components/FiringFacts.tsx';
import { showOnChart } from '../components/showOnChart.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import planner from '../planner/Planner.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import styles from './Phone.module.css';

/** What rang is shown this many at a time. */
const SHOWN = 20;

/** One line of the page: a tap charts its symbol. A watcher of a whole list has none. */
function Line({ symbol, title, children }: { symbol: string; title: string; children: ReactNode }) {
  const text = (
    <>
      <span>{title}</span>
      <small>{children}</small>
    </>
  );
  return (
    <li>
      {symbol === '*' ? (
        <div className={styles.line}>{text}</div>
      ) : (
        <button
          type="button"
          className={styles.line}
          onClick={() => {
            showOnChart(symbol);
          }}
        >
          {text}
        </button>
      )}
    </li>
  );
}

function Standing({ title, none, alerts }: { title: string; none: string; alerts: Alert[] }) {
  return (
    <section aria-label={title}>
      <h2 className={styles.heading}>{title}</h2>
      {alerts.length === 0 ? (
        <p>{none}</p>
      ) : (
        <ul className={styles.lines}>
          {alerts.map((a) => (
            <Line key={a.id} symbol={a.kind === 'break' ? '*' : a.symbol} title={a.title}>
              {a.kind === 'watcher' && <span>{watching(a)}</span>}
              <span>
                {alertStatus(a)}
                {a.firedAt !== null && (
                  <>
                    , last <EventTime time={Math.round(a.firedAt)} />
                  </>
                )}
              </span>
              {a.note !== null && a.active && <span>{a.note}</span>}
            </Line>
          ))}
        </ul>
      )}
    </section>
  );
}

/** The alerts on the phone (PH3, ADR 0322): what rang, the newest first, then each alert and each
 *  watcher with its state. To read: they are made, paused and deleted on the computer. */
export function PhoneAlerts({ className }: { className: string | undefined }) {
  const { data, error } = useAlerts();
  const [shown, setShown] = useState(SHOWN);
  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Alerts">
      <div className={styles.page}>
        {data === undefined ? (
          error === null ? (
            <Skeleton label="Reading the alerts…" />
          ) : (
            <Failed error={error} />
          )
        ) : (
          <>
            <section aria-label="What rang">
              <h2 className={styles.heading}>What rang</h2>
              {data.log.length === 0 ? (
                <p>No alert has fired yet.</p>
              ) : (
                <ul className={styles.lines}>
                  {data.log.slice(0, shown).map((f) => (
                    <Line key={f.seq} symbol={f.kind === 'break' ? '*' : f.symbol} title={f.title}>
                      <span>
                        <FiringFacts of={f} />
                      </span>
                    </Line>
                  ))}
                </ul>
              )}
              {data.log.length > shown && (
                <Button
                  onClick={() => {
                    setShown(shown + SHOWN);
                  }}
                >
                  Show more
                </Button>
              )}
            </section>
            <Standing
              title="Your alerts"
              none="No alert is set."
              alerts={data.alerts.filter((a) => a.kind !== 'watcher')}
            />
            <Standing
              title="Your watchers"
              none="No watcher is set."
              alerts={data.alerts.filter((a) => a.kind === 'watcher')}
            />
            <p className={styles.note}>
              Checked on the computer while ChartLab runs. They are made and paused there.
            </p>
          </>
        )}
      </div>
    </section>
  );
}
