import { Bell, Pause, Play, Trash2 } from 'lucide-react';
import { useState } from 'react';

import { useAlertActions, useAlerts, type Alert } from '../api/alerts.ts';
import { errorText } from '../api/client.ts';
import { useSymbols } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { askFirst } from './askFirst.ts';
import { datesIn } from './calendar.ts';
import { ConfirmDialog } from './ConfirmDialog.tsx';
import { CsvButton } from './CsvButton.tsx';
import { csvFileName } from './csv.ts';
import { alertsLog, zonesOf } from './csvTables.ts';
import { EmptyState } from './EmptyState.tsx';
import panel from './ForecastPanel.module.css';
import { EventTime } from './EventTime.tsx';
import { formatBarTime } from './formatClock.ts';
import { format, plural } from './formatNumber.ts';
import tree from './ObjectTree.module.css';
import { Skeleton } from './Skeleton.tsx';
import styles from './AlertsPanel.module.css';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { Button } from './Button.tsx';

const ICON = 15;
const HOW: Record<Alert['trigger'], string> = {
  once: 'only once',
  every: 'every time',
  rearm: 're-arms',
};

type Permission = NotificationPermission | 'unsupported';

const permissionNow = (): Permission =>
  'Notification' in window ? Notification.permission : 'unsupported';

/**
 * The Alerts tab (G8, ADR 0082): each alert with its state (a click on it shows its symbol),
 * pause or resume and delete (Undo in the toast), then the log of firings, newest first. DT7 (ADR
 * 0127): an alert's date, Expired (with Delete expired), the re-arm state, why it is silent today,
 * a late ring, and the symbols whose price is polled past the stream's 30.
 */
export function AlertsPanel() {
  const zone = useDisplayTimeZone();
  const alerts = useAlerts();
  const symbols = useSymbols().data;
  const actions = useAlertActions();
  const openModal = useUiStore((s) => s.openModal);
  const showToast = useUiStore((s) => s.showToast);
  const setSymbol = useChartStore((s) => s.setSymbol);
  const openPage = useUiStore((s) => s.openPage);
  const [clearing, setClearing] = useState(false);
  const [permission, setPermission] = useState(permissionNow);
  const failed = (e: unknown) => {
    showToast(`The alert could not be changed: ${errorText(e)}`);
  };
  const create = () => {
    openModal('alert');
  };
  const status = (a: Alert) => {
    const state = a.expired
      ? 'Expired'
      : a.active
        ? a.disarmed
          ? 'Waiting for the price back'
          : 'Active'
        : a.fired > 0 && a.trigger === 'once'
          ? 'Fired'
          : 'Paused';
    const fired = a.fired > 0 ? ` · fired ${plural(a.fired, 'time')}` : '';
    const day = a.date === null ? '' : ` · on ${datesIn(a.date)}`;
    return `${state} · ${HOW[a.trigger]}${day}${fired}`;
  };
  const data = alerts.data;
  const expired = data?.alerts.filter((a) => a.expired).length ?? 0;

  return (
    <div className={panel.panel}>
      <div className={styles.head}>
        <Button variant="primary" onClick={create}>
          Create alert
        </Button>
        {permission === 'default' && (
          <button
            type="button"
            className={styles.link}
            onClick={() => {
              void Notification.requestPermission().then(setPermission);
            }}
          >
            Allow browser notifications
          </button>
        )}
      </div>
      {permission === 'denied' && (
        <p className={panel.empty}>
          Browser notifications are blocked: allow them in this site&apos;s settings to be told
          while ChartLab is in a background tab.
        </p>
      )}
      <section className={tree.tree} aria-labelledby="alerts-list">
        <h3 id="alerts-list" className={tree.heading}>
          Your alerts
        </h3>
        {alerts.isError ? (
          <p className={panel.empty} role="alert">
            No alerts: {alerts.error.message}
          </p>
        ) : data === undefined ? (
          <Skeleton label="Reading the alerts…" />
        ) : data.alerts.length === 0 ? (
          <EmptyState icon={<Bell size={20} />} action={{ label: 'Create alert', onClick: create }}>
            Be told when a price crosses a level or an indicator meets a condition.
          </EmptyState>
        ) : (
          <ul className={tree.list}>
            {data.alerts.map((a) => (
              <li
                key={a.id}
                className={`${tree.row} ${styles.row}`}
                data-paused={!a.active || undefined}
              >
                <button
                  type="button"
                  className={`${tree.pick} ${styles.text}`}
                  title={
                    a.kind === 'break'
                      ? 'Show Sectors › Relations'
                      : `Show ${a.symbol} on the chart`
                  }
                  onClick={() => {
                    if (a.kind === 'break') openPage('research', 'relations');
                    else setSymbol(a.symbol);
                  }}
                >
                  <span>{a.title}</span>
                  <span className={styles.meta}>
                    {status(a)}
                    {a.fired > 0 && a.firedAt !== null && (
                      <>
                        , last <EventTime time={Math.round(a.firedAt)} />
                      </>
                    )}
                  </span>
                  {a.note !== null && (a.active || a.kind === 'drawing') && (
                    <span className={styles.meta}>{a.note}</span>
                  )}
                </button>
                <button
                  type="button"
                  className={tree.action}
                  aria-label={`${a.active ? 'Pause' : 'Resume'} ${a.title}`}
                  title={a.active ? 'Pause' : 'Resume'}
                  disabled={a.expired}
                  onClick={() => {
                    actions.setActive(a.id, !a.active).catch(failed);
                  }}
                >
                  {a.active ? <Pause size={ICON} /> : <Play size={ICON} />}
                </button>
                <button
                  type="button"
                  className={tree.action}
                  aria-label={`Delete ${a.title}`}
                  title="Delete"
                  onClick={() => {
                    askFirst({
                      title: `Delete the alert “${a.title}”?`,
                      message: 'Undo in the next message puts it back.',
                      confirmLabel: 'Delete alert',
                      run: () => {
                        actions
                          .remove(a.id)
                          .then(() => {
                            showToast(`Deleted alert: ${a.title}`, () => {
                              actions.create(a.body).catch(failed);
                            });
                          })
                          .catch(failed);
                      },
                    });
                  }}
                >
                  <Trash2 size={ICON} />
                </button>
              </li>
            ))}
          </ul>
        )}
        {expired > 0 && (
          <button
            type="button"
            className={styles.link}
            onClick={() => {
              actions
                .removeExpired()
                .then(() => {
                  showToast(`Deleted ${plural(expired, 'expired alert')}`);
                })
                .catch(failed);
            }}
          >
            Delete expired ({format(expired, 'count')})
          </button>
        )}
        {data !== undefined && data.polled.length > 0 && (
          <p className={panel.note}>
            Over the stream’s 30 symbols, these prices are read every 15 s: {data.polled.join(', ')}
            .
          </p>
        )}
      </section>
      {data !== undefined && (
        <section className={tree.tree} aria-labelledby="alerts-log">
          <div className={styles.logHead}>
            <h3 id="alerts-log" className={tree.heading}>
              Log
            </h3>
            {data.log.length > 0 && (
              <CsvButton
                size="sm"
                name="alerts log"
                table={() => alertsLog(data.log, zonesOf(symbols))}
                file={() => csvFileName(['alerts', 'log'])}
              />
            )}
            {data.log.length > 0 && (
              <button
                type="button"
                className={styles.link}
                onClick={() => {
                  setClearing(true);
                }}
              >
                Clear log
              </button>
            )}
          </div>
          {data.log.length === 0 ? (
            <p className={tree.empty}>No alert has fired yet.</p>
          ) : (
            <ul className={tree.list}>
              {data.log.map((f) => (
                <li key={f.seq} className={`${tree.row} ${styles.row}`}>
                  <span className={styles.text}>
                    <span>{f.title}</span>
                    <span className={styles.meta}>
                      <EventTime time={Math.round(f.time)} />
                      {f.price !== null &&
                        ` · ${format(f.price, 'price', {
                          decimals: symbols?.find((s) => s.symbol === f.symbol)?.decimals ?? 2,
                        })}`}
                      {f.late && f.due !== null && (
                        <>
                          {' · late, due '}
                          <EventTime time={Math.round(f.due)} />
                        </>
                      )}
                      {f.bar !== null && ` · bar ${formatBarTime(f.bar, zone)}`}
                      {f.earlier > 0 && ` · and ${plural(f.earlier, 'earlier bar')}`}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      <p className={`${panel.note} ${panel.section}`}>
        Checked on this computer while ChartLab runs: price alerts on every price, indicator alerts
        when a bar closes, times on the exchange’s clock. A time missed while ChartLab was closed
        rings late, the same day only. Not investment advice.
      </p>
      {clearing && data !== undefined && (
        <ConfirmDialog
          title="Clear the alert log?"
          message={`The log's ${plural(data.log.length, 'firing')} will be gone; the alerts stay.`}
          confirmLabel={`Clear ${plural(data.log.length, 'firing')}`}
          onConfirm={() => {
            setClearing(false);
            actions.clearLog().catch(failed);
          }}
          onCancel={() => {
            setClearing(false);
          }}
        />
      )}
    </div>
  );
}
