import { useQueryClient } from '@tanstack/react-query';
import {
  Bell,
  BellOff,
  ChartNoAxesGantt,
  ChartScatter,
  CircuitBoard,
  MonitorDot,
  Pause,
  Play,
} from 'lucide-react';
import { Fragment, useEffect, useState } from 'react';

import { ALERTS_KEY, parseAlerts, useAlerts, type Alert } from '../api/alerts.ts';
import { setBoardRow, useBoard, type Board, type WatchRow } from '../api/board.ts';
import { apiGet, errorText } from '../api/client.ts';
import { isHigherInterval } from '../api/indicators.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { CsvButton } from '../components/CsvButton.tsx';
import { csvFileName } from '../components/csv.ts';
import { PageEmpty } from '../components/PageEmpty.tsx';
import { formatBarTime, formatEventTime } from '../components/formatClock.ts';
import { format, plural } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import { openWatcherLanes } from '../components/openLanes.ts';
import { openPlane, openSchematic } from '../components/openPlane.ts';
import { noLogic, noPlane } from '../components/ruleTarget.ts';
import { PageHeader } from '../components/PageHeader.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { VirtualTable } from '../components/VirtualTable.tsx';
import backtest from '../components/BacktestPanel.module.css';
import planner from '../planner/Planner.module.css';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  blocking,
  blockingText,
  boardTable,
  COLUMNS,
  conditionsText,
  distanceText,
  feedText,
  filterRows,
  priceText,
  sideText,
  sortRows,
  stateText,
  STATES,
  telegramText,
  type Column,
  type Filters,
  type SortKey,
} from './boardView.ts';
import { MachineStanding } from './MachineStanding.tsx';
import styles from './WatchBoard.module.css';

const HIDDEN_KEY = 'chartlab.board.hidden';

function readHidden(): Set<Column> {
  try {
    const raw: unknown = JSON.parse(localStorage.getItem(HIDDEN_KEY) ?? '[]');
    return new Set(COLUMNS.map(([c]) => c).filter((c) => Array.isArray(raw) && raw.includes(c)));
  } catch {
    return new Set();
  }
}

/** The symbol on the chart at the watcher's interval, with the indicators its rows read. */
const holdsText = (met: boolean | null): string =>
  met === null ? 'Undecided' : met ? 'Yes' : 'No';

function openOnChart(row: WatchRow, alert: Alert | undefined) {
  const chart = useChartStore.getState();
  chart.setSymbol(row.symbol);
  chart.setInterval(row.interval);
  const rule = alert?.body.rule;
  if (rule?.kind === 'watcher') {
    const store = useIndicatorStore.getState();
    for (const ind of rule.filters.indicators ?? []) {
      const params = ind.params ?? {};
      const interval = isHigherInterval(ind.interval) ? ind.interval : undefined;
      const on = store.instances.some(
        (i) =>
          i.id === ind.id &&
          i.interval === interval &&
          JSON.stringify(i.params) === JSON.stringify(params),
      );
      if (!on) store.add(ind.id, params, {}, interval);
    }
  }
  useUiStore.getState().setView('chart');
}

/** Ticks once a second, so the prices' ages move between events. */
function useNow(): number {
  const [now, setNow] = useState(() => Date.now() / 1000);
  useEffect(() => {
    const timer = setInterval(() => {
      setNow(Date.now() / 1000);
    }, 1000);
    return () => {
      clearInterval(timer);
    };
  }, []);
  return now;
}

/**
 * The Watch board (NT6, ADR 0169): every active watcher × symbol with its state, how many of its
 * conditions hold, its distance to firing (% and ATR, on closed bars only), the live price and its
 * age, the feed, the last and next check and Telegram's state; live over the board's event stream.
 * Sorted closest to firing first (or by any column), filtered by watcher and state; a symbol opens
 * the chart with the watcher's indicators; a row pauses or mutes (Telegram only). Information,
 * not advice.
 */
export function WatchBoard({ className }: { className: string | undefined }) {
  const { board, connected } = useBoard();
  const alerts = useAlerts().data?.alerts;
  const client = useQueryClient();
  const zone = useDisplayTimeZone();
  const now = useNow();
  const ui = useUiStore.getState;
  const [sort, setSort] = useState<SortKey>('closest');
  const [up, setUp] = useState(true);
  const [filters, setFilters] = useState<Filters>({ watcher: '', state: '' });
  const [hidden, setHidden] = useState(readHidden);
  const [columnsOpen, setColumnsOpen] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);

  const all = board === null ? [] : Object.values(board.rows);
  const rows = board === null ? [] : sortRows(filterRows(all, filters), sort, up, board);
  const shown = COLUMNS.filter(([c]) => !hidden.has(c));
  const watchers = [...new Map(all.map((r) => [r.alert_id, r.title])).entries()].sort((a, b) =>
    a[1].localeCompare(b[1]),
  );
  const detail = selected === null ? undefined : board?.rows[selected];

  const toggleColumn = (c: Column) => {
    const next = new Set(hidden);
    if (next.has(c)) next.delete(c);
    else next.add(c);
    setHidden(next);
    try {
      localStorage.setItem(HIDDEN_KEY, JSON.stringify([...next]));
    } catch {
      // A blocked storage keeps the choice for this visit only.
    }
  };
  const change = (r: WatchRow, body: { paused?: boolean; muted?: boolean }) => {
    setBoardRow(r.alert_id, r.symbol, body).catch((e: unknown) => {
      ui().showError(`The row could not be changed: ${errorText(e)}`);
    });
  };
  const sortBy = (key: SortKey) => {
    setUp(sort === key ? !up : true);
    setSort(key);
  };

  const header = (id: Column, label: string) => (
    <th key={id} scope="col" aria-sort={sort === id ? (up ? 'ascending' : 'descending') : 'none'}>
      <button
        type="button"
        className={styles.sort}
        onClick={() => {
          sortBy(id);
        }}
      >
        {label}
        {sort === id ? (up ? ' ▲' : ' ▼') : ''}
      </button>
    </th>
  );
  const cell = (c: Column, r: WatchRow, b: Board) => {
    switch (c) {
      case 'watcher':
        return r.title;
      case 'symbol':
        return (
          <button
            type="button"
            className={backtest.pick}
            data-symbol-menu={r.symbol}
            title={`Open ${symbolName(r.symbol)} on the chart with the watcher's indicators`}
            onClick={() => {
              // A watcher saved since the alerts were read is read again.
              const known = alerts?.find((a) => a.id === r.alert_id);
              (known === undefined ? apiGet('/alerts', parseAlerts) : Promise.resolve(null))
                .then((fresh) => {
                  openOnChart(r, known ?? fresh?.alerts.find((a) => a.id === r.alert_id));
                })
                .catch(() => {
                  openOnChart(r, undefined);
                });
            }}
          >
            {symbolName(r.symbol)}
          </button>
        );
      case 'state':
        return (
          <button
            type="button"
            className={styles.sort}
            aria-expanded={selected === r.key}
            title={r.reason ?? 'Show its conditions'}
            onClick={() => {
              setSelected(selected === r.key ? null : r.key);
            }}
          >
            {stateText(r)}
          </button>
        );
      case 'conditions':
        return conditionsText(r);
      case 'blocking': {
        const text = blockingText(r);
        return (
          <span className={styles.clip} title={text}>
            {text}
          </span>
        );
      }
      case 'distance': {
        const c = blocking(r);
        return c === null ? '—' : distanceText(r, c);
      }
      case 'price':
        return priceText(r, b.prices, now);
      case 'feed':
        return feedText(r, b.prices);
      case 'checked':
        return r.checked_at == null ? '—' : formatEventTime(Math.floor(r.checked_at), zone, now);
      case 'next':
        if (r.next_check == null) return '—';
        // Its bar's close has passed and the bar is not in yet.
        return `${formatBarTime(Math.floor(r.next_check), zone)}${r.next_check < now ? ' · due' : ''}`;
      case 'telegram':
        return telegramText(r, b.telegram);
    }
  };

  const actions = (
    <>
      <Button
        aria-expanded={columnsOpen}
        onClick={() => {
          setColumnsOpen(!columnsOpen);
        }}
      >
        Columns
      </Button>
      {rows.length > 0 && board !== null && (
        <CsvButton
          name="watch board"
          table={() => boardTable(rows, board)}
          file={() => csvFileName(['watch-board'])}
        />
      )}
    </>
  );

  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Watch board">
      <PageHeader title="Watch board" actions={actions} guide="guide-chart#the-watch-board" />
      <div className={styles.page}>
        {!connected && (
          <p className={planner.error} role="status">
            The board lost its connection to the backend; trying again.
          </p>
        )}
        {columnsOpen && (
          <fieldset className={styles.columns}>
            <legend>Columns shown</legend>
            {COLUMNS.map(([c, label]) => (
              <label key={c} className={styles.check}>
                <input
                  type="checkbox"
                  checked={!hidden.has(c)}
                  onChange={() => {
                    toggleColumn(c);
                  }}
                />
                {label}
              </label>
            ))}
          </fieldset>
        )}
        {board !== null && all.length === 0 ? (
          <PageEmpty
            icon={<MonitorDot size={28} />}
            action={{
              label: 'Create watcher',
              onClick: () => {
                ui().openWatcher();
              },
            }}
          >
            No active watchers. Each active watcher puts a row here for each of its symbols: its
            state, how many of its conditions hold and how far it is from firing, on closed bars.
          </PageEmpty>
        ) : (
          <>
            <div className={styles.bar}>
              <label className={styles.field}>
                Watcher
                <select
                  aria-label="Filter by watcher"
                  value={filters.watcher}
                  onChange={(e) => {
                    setFilters({ ...filters, watcher: e.target.value });
                  }}
                >
                  <option value="">Every watcher</option>
                  {watchers.map(([id, title]) => (
                    <option key={id} value={id}>
                      {title}
                    </option>
                  ))}
                </select>
              </label>
              <label className={styles.field}>
                State
                <select
                  aria-label="Filter by state"
                  value={filters.state}
                  onChange={(e) => {
                    setFilters({ ...filters, state: e.target.value as Filters['state'] });
                  }}
                >
                  <option value="">Every state</option>
                  {STATES.map(([s, label]) => (
                    <option key={s} value={s}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <Button
                aria-pressed={sort === 'closest'}
                onClick={() => {
                  setSort('closest');
                  setUp(true);
                }}
              >
                Closest to firing
              </Button>
              <span className={planner.note} role="status">
                {board === null
                  ? 'Loading the board…'
                  : `${plural(rows.length, 'row')} of ${format(all.length, 'count')}. Distances on closed bars only; the price is live.`}
              </span>
            </div>
            {board !== null && rows.length === 0 && (
              <p className={planner.note}>
                No row matches these filters.{' '}
                <button
                  type="button"
                  className={backtest.pick}
                  onClick={() => {
                    setFilters({ watcher: '', state: '' });
                  }}
                >
                  Clear filters
                </button>
              </p>
            )}
            {board !== null && rows.length > 0 && (
              <VirtualTable
                label="Watch board rows"
                className={planner.tableFrame}
                tableClassName={planner.table}
                height={520}
                count={rows.length}
                head={
                  <tr>
                    {shown.map(([c, label]) => header(c, label))}
                    <th scope="col">Row</th>
                  </tr>
                }
                row={(i) => {
                  const r = rows[i];
                  if (r === undefined) return null;
                  const name = symbolName(r.symbol);
                  const [without, flat] = [
                    noLogic(r.strategy),
                    noPlane(r.strategy, r.machine != null),
                  ];
                  return (
                    <tr key={r.key} className={r.state === 'fired' ? styles.fired : undefined}>
                      {shown.map(([c]) => (
                        <td key={c}>{cell(c, r, board)}</td>
                      ))}
                      <td className={styles.rowActions}>
                        <IconButton
                          label={`Logic analyzer: ${r.title} on ${name}`}
                          tooltip={without ?? 'Logic analyzer'}
                          icon={<ChartNoAxesGantt size={14} />}
                          tooltipSide="left"
                          disabled={without !== null}
                          onClick={() => {
                            // The watcher may be newer than the alerts the page holds.
                            void client.invalidateQueries({ queryKey: ALERTS_KEY });
                            openWatcherLanes(r.alert_id, r.interval, r.symbol);
                          }}
                        />
                        <IconButton
                          label={`Phase plane: ${r.title} on ${name}`}
                          tooltip={flat ?? 'Phase plane'}
                          icon={<ChartScatter size={14} />}
                          tooltipSide="left"
                          disabled={flat !== null}
                          onClick={() => {
                            void client.invalidateQueries({ queryKey: ALERTS_KEY });
                            openPlane({ kind: 'watcher', alertId: r.alert_id }, r.symbol);
                          }}
                        />
                        <IconButton
                          label={`Schematic: ${r.title} on ${name}`}
                          tooltip={without ?? 'Schematic'}
                          icon={<CircuitBoard size={14} />}
                          tooltipSide="left"
                          disabled={without !== null}
                          onClick={() => {
                            void client.invalidateQueries({ queryKey: ALERTS_KEY });
                            openSchematic({ kind: 'watcher', alertId: r.alert_id }, r.symbol);
                          }}
                        />
                        <IconButton
                          label={r.paused ? `Resume ${name}` : `Pause ${name}`}
                          icon={r.paused ? <Play size={14} /> : <Pause size={14} />}
                          tooltipSide="left"
                          onClick={() => {
                            change(r, { paused: !r.paused });
                          }}
                        />
                        <IconButton
                          label={
                            r.muted ? `Unmute ${name} on Telegram` : `Mute ${name} on Telegram`
                          }
                          icon={r.muted ? <Bell size={14} /> : <BellOff size={14} />}
                          tooltipSide="left"
                          onClick={() => {
                            change(r, { muted: !r.muted });
                          }}
                        />
                      </td>
                    </tr>
                  );
                }}
              />
            )}
            {detail !== undefined && (
              <section
                className={styles.detail}
                aria-label={`${detail.title} on ${symbolName(detail.symbol)}`}
              >
                <h3>
                  {detail.title} · {symbolName(detail.symbol)} · {detail.interval} bars
                </h3>
                {detail.reason != null && <p className={planner.note}>{detail.reason}</p>}
                {detail.machine != null && (
                  <MachineStanding
                    machine={detail.machine}
                    decimals={detail.decimals ?? undefined}
                  />
                )}
                {(detail.conditions ?? []).length === 0 ? (
                  <p className={planner.note}>
                    {detail.strategy
                      ? 'A Python strategy: its state only, no conditions to measure.'
                      : detail.machine != null
                        ? 'No row leaves this state.'
                        : 'No conditions read yet.'}
                  </p>
                ) : (
                  <table className={planner.table} aria-label="Conditions">
                    <thead>
                      <tr>
                        <th scope="col">Group</th>
                        <th scope="col">Condition</th>
                        <th scope="col">Value</th>
                        <th scope="col">Threshold</th>
                        <th scope="col">Holds</th>
                        <th scope="col">Distance</th>
                        <th scope="col">Distance %</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(detail.conditions ?? []).map((c, i, all) => {
                        const group = detail.groups?.[c.group];
                        const first = c.group !== all[i - 1]?.group;
                        return (
                          <Fragment key={i}>
                            {first && group !== undefined && group.label !== 'all of' && (
                              <tr>
                                <td>{format(c.group + 1, 'count')}</td>
                                <th scope="row">{group.label}</th>
                                <td>{format(group.score, group.kind)}</td>
                                <td>—</td>
                                <td>{holdsText(group.met)}</td>
                                <td>—</td>
                                <td>—</td>
                              </tr>
                            )}
                            <tr className={i === detail.deciding ? styles.deciding : undefined}>
                              <td>{format(c.group + 1, 'count')}</td>
                              <th scope="row" style={{ paddingLeft: `${String(c.depth)}rem` }}>
                                {c.label}
                                {i === detail.deciding && (
                                  <Badge tone="warning" className={styles.blocks}>
                                    Blocks
                                  </Badge>
                                )}
                              </th>
                              <td>{sideText(detail, c, 'left')}</td>
                              <td>{sideText(detail, c, 'right')}</td>
                              <td>{holdsText(c.met)}</td>
                              <td>{distanceText(detail, c)}</td>
                              <td>{format(c.pct, 'percent')}</td>
                            </tr>
                          </Fragment>
                        );
                      })}
                    </tbody>
                  </table>
                )}
              </section>
            )}
            <p className={planner.note}>
              Values of closed bars and of trades that already arrived, not advice.
            </p>
          </>
        )}
      </div>
    </section>
  );
}
