import { useQueryClient } from '@tanstack/react-query';
import { Fragment, useState } from 'react';

import {
  BACKFILL_KEY,
  INTRADAY,
  markFlow,
  markMinute,
  pauseBackfill,
  startBackfill,
  useBackfill,
  type BackfillRow,
  type BackfillStatus,
  type Depth,
} from '../api/backfill.ts';
import { errorText } from '../api/client.ts';
import { historyStart, sourceLabel } from '../api/bars.ts';
import { useSymbols } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { ConfirmDialog } from './ConfirmDialog.tsx';
import styles from './DataQualityPanel.module.css';
import { formatBytes } from './formatBytes.ts';
import { datesIn } from './calendar.ts';
import { Button } from './Button.tsx';
import { symbolName } from './symbolName.ts';

const STATE_LABEL: Record<BackfillRow['state'], string> = {
  running: 'downloading',
  error: 'failed',
  done: 'complete',
  queued: 'queued',
  idle: 'not started',
};

/** Symbol, 1D, the auctions, the news, the intraday series, the 1m mark and the order flow. */
const COLUMNS = INTRADAY.length + 6;
type Mark = 'minute' | 'flow';

/** A series' depth in a narrow cell: the year its bars start, or the year reached so far. */
function depthText(depth: Depth | null | undefined): string {
  if (depth === undefined) return '';
  if (depth === null) return '—';
  return depth.complete
    ? (depth.first ?? depth.coveredFrom).slice(0, 4)
    : `${depth.coveredFrom.slice(0, 4)}…`;
}

function depthTitle(
  depth: Depth | null | undefined,
  item = 'bar',
  type?: string,
): string | undefined {
  if (depth === undefined) return 'No provider has this series back to 2016';
  if (depth === null) return 'Nothing cached yet';
  const first = depth.first === null ? `no ${item}s` : `first ${item} ${datesIn(depth.first)}`;
  const source = sourceLabel(depth.source, type);
  return `Asked from ${datesIn(depth.coveredFrom)}, ${first}, ${source}${depth.complete ? ', complete' : ''}`;
}

/** What the queue is doing, in one line. */
function summary(s: BackfillStatus): string {
  if (!s.enabled) return 'OFFLINE=1 serves fixtures only: nothing is downloaded.';
  const share = s.totalDays > 0 ? `${String(Math.floor((100 * s.doneDays) / s.totalDays))}%` : null;
  const reached = share === null ? '' : ` ${share} of the intraday history since 2016 is here.`;
  if (!s.available) {
    return 'Daily bars download by themselves. Intraday bars back to 2016 need alpaca in DATA_PROVIDERS.';
  }
  if (s.blocked) return `Waiting: another backfill is running (scripts/backfill).${reached}`;
  if (s.current !== null) {
    const { symbol, series } = s.current;
    const doing =
      series === 'actions'
        ? `Checking the corporate actions of ${symbolName(symbol)}`
        : series === 'flow'
          ? `Downloading the order flow of ${symbolName(symbol)}`
          : series === 'auctions' || series === 'news'
            ? `Downloading the ${series} of ${symbolName(symbol)}`
            : `Downloading ${symbolName(symbol)} ${series}`;
    return `${doing}.${reached}`;
  }
  if (s.running) return `Running: nothing is left to download right now.${reached}`;
  return `Not running: daily bars only.${reached}`;
}

/**
 * The backfill queue (E1, ADR 0066): every symbol's depth in each series, its state and its last
 * error, read from the cache; Start and Pause for the intraday bars back to 2016; the mark that
 * adds a symbol's 1m bars; and the mark that downloads its order flow (E10, ADR 0072). Each mark
 * shows what it takes before it is set.
 */
export function BackfillSection() {
  const backfill = useBackfill();
  const client = useQueryClient();
  const setSymbol = useChartStore((s) => s.setSymbol);
  const [error, setError] = useState<string | null>(null);
  const [marking, setMarking] = useState<{ row: BackfillRow; what: Mark } | null>(null);
  const status = backfill.data;
  const symbols = useSymbols().data;
  const typeOf = (row: BackfillRow) => symbols?.find((s) => s.symbol === row.symbol)?.type;
  const from = (row: BackfillRow) => historyStart(typeOf(row));

  const apply = (change: Promise<BackfillStatus>) => {
    setError(null);
    change.then(
      (next) => {
        client.setQueryData(BACKFILL_KEY, next);
      },
      (e: unknown) => {
        setError(errorText(e));
      },
    );
  };
  const mark = (row: BackfillRow, what: Mark, on: boolean) => {
    apply((what === 'flow' ? markFlow : markMinute)(row.symbol, on));
  };

  return (
    <section aria-label="Backfill">
      <h3 className={styles.heading}>Backfill</h3>
      {backfill.isError && <p className={styles.note}>{errorText(backfill.error)}</p>}
      {status !== undefined && (
        <>
          <p className={styles.note} role="status">
            {summary(status)}
          </p>
          {status.available && (
            <div className={styles.compare}>
              <Button
                size="sm"
                onClick={() => {
                  apply(status.running ? pauseBackfill() : startBackfill());
                }}
              >
                {status.running ? 'Pause backfill' : 'Start backfill'}
              </Button>
              <span className={styles.source}>{formatBytes(status.freeBytes)} free</span>
            </div>
          )}
          {error !== null && (
            <p className={styles.note} role="alert">
              {error}
            </p>
          )}
          {status.rows.length > 0 && (
            <>
              {/* Wider than the panel: it scrolls on its own, its header kept (UX13). */}
              <div
                className={styles.tableScroll}
                role="region"
                aria-label="Backfill table"
                tabIndex={0}
              >
                <table className={styles.table} aria-label="Backfill by symbol">
                  <thead>
                    <tr>
                      <th scope="col">Symbol</th>
                      <th scope="col">1D</th>
                      <th
                        scope="col"
                        title="The official opening and closing auctions (US stocks and ETFs), back to 2016"
                      >
                        Auctions
                      </th>
                      <th scope="col" title="The news headlines (US stocks and ETFs), back to 2015">
                        News
                      </th>
                      {INTRADAY.map((s) => (
                        <th key={s} scope="col">
                          {s}
                        </th>
                      ))}
                      <th scope="col" title="Backfill its 1m bars to 2016">
                        1m to 2016
                      </th>
                      <th
                        scope="col"
                        title={`Download its order flow: the trades and quotes of its ${String(status.flowSessions)} most recent sessions, and each new one`}
                      >
                        Order flow
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {status.rows.map((row) => (
                      <Fragment key={row.symbol}>
                        <tr className={row.state === 'error' ? styles.off : undefined}>
                          <th scope="row">
                            <button
                              type="button"
                              className={styles.symbol}
                              title={STATE_LABEL[row.state]}
                              onClick={() => {
                                setSymbol(row.symbol);
                              }}
                            >
                              {row.display}
                            </button>
                            {row.state === 'running' && <span aria-label="downloading"> ↓</span>}
                          </th>
                          <td title={depthTitle(row.daily)}>{depthText(row.daily)}</td>
                          <td
                            title={
                              row.auctions === null
                                ? 'None: not a US stock or ETF, or nothing downloaded yet'
                                : depthTitle(row.auctions)
                            }
                          >
                            {depthText(row.auctions)}
                          </td>
                          <td
                            title={
                              row.news === null
                                ? 'None: not a US stock or ETF, or nothing downloaded yet'
                                : depthTitle(row.news, 'headline')
                            }
                          >
                            {depthText(row.news)}
                          </td>
                          {INTRADAY.map((s) => (
                            <td key={s} title={depthTitle(row.intraday[s], 'bar', typeOf(row))}>
                              {depthText(row.intraday[s])}
                            </td>
                          ))}
                          <td>
                            {row.minuteBytes !== null && (
                              <input
                                type="checkbox"
                                aria-label={`Backfill 1m bars of ${row.display} to ${from(row)}`}
                                checked={row.marked}
                                onChange={(event) => {
                                  if (event.target.checked) setMarking({ row, what: 'minute' });
                                  else mark(row, 'minute', false);
                                }}
                              />
                            )}
                          </td>
                          <td>
                            {(row.flowDone !== null || row.flowMarked) && (
                              <label
                                title={
                                  row.flowDone === null
                                    ? 'No provider has its trades and quotes any more: unmark it'
                                    : `${String(row.flowDone)} of its ${String(status.flowSessions)} recent sessions are stored`
                                }
                              >
                                <input
                                  type="checkbox"
                                  aria-label={`Download the order flow of ${row.display}`}
                                  checked={row.flowMarked}
                                  onChange={(event) => {
                                    if (event.target.checked) setMarking({ row, what: 'flow' });
                                    else mark(row, 'flow', false);
                                  }}
                                />
                                {row.flowDone !== null &&
                                  (row.flowMarked || row.flowDone > 0) &&
                                  ` ${String(row.flowDone)}/${String(status.flowSessions)}`}
                              </label>
                            )}
                          </td>
                        </tr>
                        {row.error !== null && (
                          <tr className={styles.off}>
                            <td colSpan={COLUMNS} className={styles.rowError}>
                              {row.display} {row.errorSeries}: {row.error}
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className={styles.note}>
                A year: complete from its first bar. A year and …: reached so far. Hover a cell for
                its source and dates. Auctions download with the daily bars, for auction fills and
                the Auction Volume indicator. 1m to 2016: for a coin, from 2021, where Alpaca's
                crypto history starts. Order flow feeds the Order Flow indicator: each session
                downloads after it closes, and sessions stored whole are counted.
              </p>
            </>
          )}
        </>
      )}
      {marking !== null && status !== undefined && marking.what === 'minute' && (
        <ConfirmDialog
          title={`Backfill the 1m bars of ${marking.row.display} to ${from(marking.row)}?`}
          message={`About ${formatBytes(marking.row.minuteBytes ?? 0)} on disk (${formatBytes(status.freeBytes)} free). They download in the background while the backfill runs; unmarking later keeps what is cached.`}
          confirmLabel="Mark for 1m"
          onConfirm={() => {
            mark(marking.row, 'minute', true);
            setMarking(null);
          }}
          onCancel={() => {
            setMarking(null);
          }}
        />
      )}
      {marking !== null && status !== undefined && marking.what === 'flow' && (
        <ConfirmDialog
          title={`Download the order flow of ${marking.row.display}?`}
          message={`Its ${String(status.flowSessions)} most recent sessions, and each new one after it closes. About ${formatBytes(marking.row.flowBytes ?? 0)} on disk (${formatBytes(status.freeBytes)} free): only sums a minute are stored, never the trades. Downloading every trade and quote is the heavy part: roughly 2 to 10 minutes of Alpaca calls a session (an estimate, not measured), in the background after the bars while the backfill runs. Unmarking later keeps what is stored.`}
          confirmLabel="Mark for order flow"
          onConfirm={() => {
            mark(marking.row, 'flow', true);
            setMarking(null);
          }}
          onCancel={() => {
            setMarking(null);
          }}
        />
      )}
    </section>
  );
}
