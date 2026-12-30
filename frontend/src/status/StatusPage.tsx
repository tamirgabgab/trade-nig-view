import type { ReactNode } from 'react';

import { errorText } from '../api/client.ts';
import { useStatus, type ServiceRow } from '../api/status.ts';
import { Badge, type BadgeTone } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { EventTime } from '../components/EventTime.tsx';
import { formatBarTime } from '../components/formatClock.ts';
import { plural } from '../components/formatNumber.ts';
import { PageHeader } from '../components/PageHeader.tsx';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import planner from '../planner/Planner.module.css';
import { useUiStore } from '../store/uiStore.ts';
import { serviceLink } from './serviceLink.ts';
import styles from './Status.module.css';

const STATES: Record<ServiceRow['state'], [string, BadgeTone]> = {
  working: ['Working', 'neutral'],
  waiting: ['Waiting', 'neutral'],
  off: ['Off', 'neutral'],
  late: ['Late', 'warning'],
  failed: ['Not working', 'warning'],
};

function Service({ row, now }: { row: ServiceRow; now: number }) {
  const zone = useDisplayTimeZone();
  const [state, tone] = STATES[row.state];
  const link = serviceLink(row.id);
  return (
    <li className={styles.row}>
      <Badge tone={tone} className={styles.state}>
        {state}
      </Badge>
      <div className={styles.what}>
        <strong className={styles.name}>{row.name}</strong>
        <span className={styles.muted}>{row.about}</span>
      </div>
      <div className={styles.what}>
        {row.detail !== '' && <span>{datesIn(row.detail)}</span>}
        {row.error !== null && <span className={styles.error}>{row.error}</span>}
        {row.help !== null && <span>{row.help}</span>}
        {row.since !== null && (
          <span className={styles.muted}>
            So since <EventTime time={row.since} />
          </span>
        )}
      </div>
      <div className={styles.times}>
        {row.last !== null && (
          <span>
            Last <EventTime time={row.last} />
          </span>
        )}
        {row.next !== null && (
          <span>
            Next {row.next > now ? formatBarTime(Math.round(row.next / 60) * 60, zone) : 'soon'}
          </span>
        )}
      </div>
      {link !== null && (
        <Button variant="ghost" size="sm" className={styles.go} onClick={link[1]}>
          {link[0]}
        </Button>
      )}
    </li>
  );
}

/**
 * Status (DH8, ADR 0298): the services that work behind the pages, each with its state, when it
 * last worked, when it does next, and, while it does not, why and what to do. The top bar's dot
 * opens it. It only shows: nothing is started or stopped here.
 */
export function StatusPage({ className }: { className: string | undefined }) {
  const shown = useUiStore((s) => s.view === 'status');
  const { data, error } = useStatus(shown);
  const group = (title: string, rows: ServiceRow[]): ReactNode =>
    rows.length > 0 && (
      <Card title={title} className={styles.group}>
        <ul className={styles.rows}>
          {rows.map((row) => (
            <Service key={row.id} row={row} now={data?.checked ?? 0} />
          ))}
        </ul>
      </Card>
    );
  const fault = (s: ServiceRow) => s.state === 'late' || s.state === 'failed';
  const fine = data?.services.filter((s) => !fault(s)) ?? [];
  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Status">
      <PageHeader title="Status" guide="guide-troubleshooting#the-status-page" />
      <div className={styles.body}>
        {data === undefined ? (
          <p role="status">{error === null ? 'Reading the services…' : errorText(error)}</p>
        ) : (
          <>
            <p className={styles.summary}>
              {data.attention === 0
                ? 'Every background service works, or is off by a setting.'
                : `${plural(data.attention, 'service')} ${data.attention === 1 ? 'needs' : 'need'} attention.`}{' '}
              <span className={styles.muted}>
                Checked <EventTime time={data.checked} />
              </span>
            </p>
            {group('Needs attention', data.services.filter(fault))}
            {group(
              'All the time',
              fine.filter((s) => s.always),
            )}
            {group(
              'When asked for',
              fine.filter((s) => !s.always),
            )}
          </>
        )}
      </div>
    </section>
  );
}
