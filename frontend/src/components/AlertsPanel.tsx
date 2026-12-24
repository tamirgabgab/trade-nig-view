import {
  Bell,
  ChartNoAxesGantt,
  ChartScatter,
  CircuitBoard,
  CopyPlus,
  Pause,
  Play,
  Radar,
  Trash2,
} from 'lucide-react';
import { useState } from 'react';

import { useAlertActions, useAlerts, type Alert } from '../api/alerts.ts';
import { errorText } from '../api/client.ts';
import { useSymbols } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { followWatcher } from '../store/laneLooks.ts';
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
import { FollowUpsTab } from './FollowUpsTab.tsx';
import { formatBarTime } from './formatClock.ts';
import { format, plural } from './formatNumber.ts';
import tree from './ObjectTree.module.css';
import { openWatcherLanes } from './openLanes.ts';
import { openPlane, openSchematic } from './openPlane.ts';
import { noLogic, noPlane } from './ruleTarget.ts';
import { Skeleton } from './Skeleton.tsx';
import { symbolName } from './symbolName.ts';
import { tabPanel } from './tabPanel.ts';
import { Tabs } from './Tabs.tsx';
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
type Tab = 'alerts' | 'watchers' | 'follow-ups';
const TABS = [
  ['alerts', 'Alerts'],
  ['watchers', 'Watchers'],
  ['follow-ups', 'Follow-ups'],
] as const;

/** A watcher's symbols and bars (NT2). */
function watching(a: Alert): string | null {
  const rule = a.body.rule;
  if (rule.kind !== 'watcher') return null;
  const who =
    rule.scope?.watchlist != null
      ? `watchlist ${rule.scope.watchlist}`
      : rule.scope?.universe === 'trading'
        ? 'the trading universe'
        : rule.scope?.universe === 'research'
          ? 'the research universe, nightly'
          : symbolName(a.symbol);
  const what =
    rule.strategy != null
      ? ` · strategies/${rule.strategy.name}.py, ${rule.strategy.side} entry`
      : rule.machine != null
        ? ` · a machine of ${plural(rule.machine.states.length, 'state')}`
        : '';
  return `${who} · ${rule.interval} bars${what}`;
}

/** Why its lanes and schematic, or its `plane`, are off (null: they are on). */
const without = ({ body: { rule } }: Alert, plane = false) =>
  rule.kind !== 'watcher'
    ? null
    : plane
      ? noPlane(rule.strategy != null, rule.machine != null)
      : noLogic(rule.strategy != null);

const permissionNow = (): Permission =>
  'Notification' in window ? Notification.permission : 'unsupported';

/**
 * The Alerts tab (G8, ADR 0082): each alert with its state (a click on it shows its symbol),
 * pause or resume and delete (Undo in the toast), then the log of firings, newest first. DT7 (ADR
 * 0127): an alert's date, Expired (with Delete expired), the re-arm state, why it is silent today,
 * a late ring, and the symbols whose price is polled past the stream's 30. NT2 (ADR 0165): the
 * Watchers tab, with its own Create watcher. NT4 (ADR 0167): the Follow-ups tab. NT6 (ADR 0169):
 * Open the board.
 */
export function AlertsPanel() {
  const zone = useDisplayTimeZone();
  const alerts = useAlerts();
  const symbols = useSymbols().data;
  const actions = useAlertActions();
  const openModal = useUiStore((s) => s.openModal);
  const openWatcher = useUiStore((s) => s.openWatcher);
  const [tab, setTab] = useState<Tab>('alerts');
  const watchers = tab === 'watchers';
  const showToast = useUiStore((s) => s.showToast);
  const setSymbol = useChartStore((s) => s.setSymbol);
  const openPage = useUiStore((s) => s.openPage);
  const setView = useUiStore((s) => s.setView);
  const [clearing, setClearing] = useState(false);
  const [permission, setPermission] = useState(permissionNow);
  const failed = (e: unknown) => {
    useUiStore.getState().showError(`The alert could not be changed: ${errorText(e)}`);
  };
  const create = () => {
    if (watchers) openWatcher();
    else openModal('alert');
  };
  const createLabel = watchers ? 'Create watcher' : 'Create alert';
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
  const listed = data?.alerts.filter((a) => (a.kind === 'watcher') === watchers) ?? [];
  const expired = listed.filter((a) => a.expired).length;

  return (
    <div className={panel.panel}>
      <Tabs id="alerts" label="Alerts and watchers" tabs={TABS} value={tab} onChange={setTab} />
      <div {...tabPanel('alerts', tab)}>
        {tab === 'follow-ups' ? (
          <FollowUpsTab />
        ) : (
          <>
            <div className={styles.head}>
              {/* An empty list has the button in its middle (QW2). */}
              {(data === undefined || listed.length > 0) && (
                <Button variant="primary" onClick={create}>
                  {createLabel}
                </Button>
              )}
              {watchers && (
                <Button
                  onClick={() => {
                    setView('board');
                  }}
                >
                  Open the board
                </Button>
              )}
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
                Browser notifications are blocked: allow them in this site&apos;s settings to be
                told while ChartLab is in a background tab.
              </p>
            )}
            <section className={tree.tree} aria-labelledby="alerts-list">
              <h3 id="alerts-list" className={tree.heading}>
                {watchers ? 'Your watchers' : 'Your alerts'}
              </h3>
              {alerts.isError ? (
                <p className={panel.empty} role="alert">
                  No alerts: {alerts.error.message}
                </p>
              ) : data === undefined ? (
                <Skeleton label="Reading the alerts…" />
              ) : listed.length === 0 ? (
                <EmptyState
                  icon={watchers ? <Radar size={20} /> : <Bell size={20} />}
                  action={{ label: createLabel, onClick: create }}
                >
                  {watchers
                    ? 'Be told when a rule turns true on a closed bar of a symbol, a watchlist or the universe.'
                    : 'Be told when a price crosses a level or an indicator meets a condition.'}
                </EmptyState>
              ) : (
                <ul className={tree.list}>
                  {listed.map((a) => (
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
                            : a.symbol === '*'
                              ? (watching(a) ?? undefined)
                              : `Show ${symbolName(a.symbol)} on the chart`
                        }
                        onClick={() => {
                          if (a.kind === 'break') openPage('research', 'relations');
                          else if (a.symbol !== '*') setSymbol(a.symbol);
                        }}
                      >
                        <span>{a.title}</span>
                        {a.kind === 'watcher' && <span className={styles.meta}>{watching(a)}</span>}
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
                      {a.body.rule.kind === 'watcher' && (
                        <button
                          type="button"
                          className={tree.action}
                          aria-label={`Logic analyzer: ${a.title}`}
                          title={without(a) ?? 'Logic analyzer'}
                          disabled={without(a) !== null}
                          onClick={() => {
                            const { rule } = a.body;
                            if (rule.kind !== 'watcher') return;
                            openWatcherLanes(
                              a.id,
                              rule.interval,
                              a.symbol === '*' ? null : a.symbol,
                            );
                          }}
                        >
                          <ChartNoAxesGantt size={ICON} />
                        </button>
                      )}
                      {a.body.rule.kind === 'watcher' && (
                        <button
                          type="button"
                          className={tree.action}
                          aria-label={`Phase plane: ${a.title}`}
                          title={without(a, true) ?? 'Phase plane'}
                          disabled={without(a, true) !== null}
                          onClick={() => {
                            openPlane(
                              { kind: 'watcher', alertId: a.id },
                              a.symbol === '*' ? null : a.symbol,
                            );
                          }}
                        >
                          <ChartScatter size={ICON} />
                        </button>
                      )}
                      {a.body.rule.kind === 'watcher' && (
                        <button
                          type="button"
                          className={tree.action}
                          aria-label={`Schematic: ${a.title}`}
                          title={without(a) ?? 'Schematic'}
                          disabled={without(a) !== null}
                          onClick={() => {
                            openSchematic(
                              { kind: 'watcher', alertId: a.id },
                              a.symbol === '*' ? null : a.symbol,
                            );
                          }}
                        >
                          <CircuitBoard size={ICON} />
                        </button>
                      )}
                      {a.kind === 'watcher' && (
                        <button
                          type="button"
                          className={tree.action}
                          aria-label={`Edit a copy: ${a.title}`}
                          title="Edit a copy"
                          onClick={() => {
                            openWatcher(a);
                          }}
                        >
                          <CopyPlus size={ICON} />
                        </button>
                      )}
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
                                    actions
                                      .create(a.body)
                                      .then((made) => {
                                        followWatcher(a.id, made.id);
                                      })
                                      .catch(failed);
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
              {!watchers && data !== undefined && data.polled.length > 0 && (
                <p className={panel.note}>
                  Over the stream’s 30 symbols, these prices are read every 15 s:{' '}
                  {data.polled.map(symbolName).join(', ')}.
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
                                decimals:
                                  symbols?.find((s) => s.symbol === f.symbol)?.decimals ?? 2,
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
              {watchers
                ? 'Checked on this computer while ChartLab runs, when each bar closes, on each symbol. A watcher fires when its rule turns true, never on the bars before it was created; a bar closed while ChartLab was off fires once, late. A matched rule, not advice.'
                : 'Checked on this computer while ChartLab runs: price alerts on every price, indicator alerts when a bar closes, times on the exchange’s clock. A time missed while ChartLab was closed rings late, the same day only. Not investment advice.'}
            </p>
          </>
        )}
      </div>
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
