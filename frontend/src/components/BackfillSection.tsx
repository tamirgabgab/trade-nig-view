import { useQueryClient } from '@tanstack/react-query';
import { Fragment, useState } from 'react';

import {
  BACKFILL_KEY,
  INTRADAY,
  markMinute,
  pauseBackfill,
  startBackfill,
  useBackfill,
  type BackfillRow,
  type BackfillStatus,
  type Depth,
} from '../api/backfill.ts';
import { errorText } from '../api/client.ts';
import { useChartStore } from '../store/chartStore.ts';
import { ConfirmDialog } from './ConfirmDialog.tsx';
import styles from './DataQualityPanel.module.css';
import { formatBytes } from './formatBytes.ts';

const SOURCE_LABEL: Record<string, string> = { alpaca: 'Alpaca SIP', yahoo: 'Yahoo' };
const STATE_LABEL: Record<BackfillRow['state'], string> = {
  running: 'downloading',
  error: 'failed',
  done: 'complete',
  queued: 'queued',
  idle: 'not started',
};

/** Symbol, 1D, the intraday series and the 1m mark. */
const COLUMNS = INTRADAY.length + 3;

/** A series' depth in a narrow cell: the year its bars start, or the year reached so far. */
function depthText(depth: Depth | null | undefined): string {
  if (depth === undefined) return '';
  if (depth === null) return '—';
  return depth.complete
    ? (depth.first ?? depth.coveredFrom).slice(0, 4)
    : `${depth.coveredFrom.slice(0, 4)}…`;
}

function depthTitle(depth: Depth | null | undefined): string | undefined {
  if (depth === undefined) return 'No provider has this series back to 2016';
  if (depth === null) return 'Nothing cached yet';
  const first = depth.first === null ? 'no bars' : `first bar ${depth.first}`;
  const source = SOURCE_LABEL[depth.source] ?? depth.source;
  return `Asked from ${depth.coveredFrom}, ${first}, ${source}${depth.complete ? ', complete' : ''}`;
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
        ? `Checking the corporate actions of ${symbol}`
        : `Downloading ${symbol} ${series}`;
    return `${doing}.${reached}`;
  }
  if (s.running) return `Running: nothing is left to download right now.${reached}`;
  return `Not running: daily bars only.${reached}`;
}

/**
 * The backfill queue (E1, ADR 0066): every symbol's depth in each series, its state and its last
 * error, read from the cache; Start and Pause for the intraday bars back to 2016; and the mark
 * that adds a symbol's 1m bars, with the disk it takes shown before it is set.
 */
export function BackfillSection() {
  const backfill = useBackfill();
  const client = useQueryClient();
  const setSymbol = useChartStore((s) => s.setSymbol);
  const [error, setError] = useState<string | null>(null);
  const [marking, setMarking] = useState<BackfillRow | null>(null);
  const status = backfill.data;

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
  const mark = (row: BackfillRow, on: boolean) => {
    apply(markMinute(row.symbol, on));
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
              <button
                type="button"
                className={styles.button}
                onClick={() => {
                  apply(status.running ? pauseBackfill() : startBackfill());
                }}
              >
                {status.running ? 'Pause backfill' : 'Start backfill'}
              </button>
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
              <table className={styles.table} aria-label="Backfill by symbol">
                <thead>
                  <tr>
                    <th scope="col">Symbol</th>
                    <th scope="col">1D</th>
                    {INTRADAY.map((s) => (
                      <th key={s} scope="col">
                        {s}
                      </th>
                    ))}
                    <th scope="col" title="Backfill its 1m bars to 2016">
                      1m to 2016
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
                        {INTRADAY.map((s) => (
                          <td key={s} title={depthTitle(row.intraday[s])}>
                            {depthText(row.intraday[s])}
                          </td>
                        ))}
                        <td>
                          {row.minuteBytes !== null && (
                            <input
                              type="checkbox"
                              aria-label={`Backfill 1m bars of ${row.display} to 2016`}
                              checked={row.marked}
                              onChange={(event) => {
                                if (event.target.checked) setMarking(row);
                                else mark(row, false);
                              }}
                            />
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
              <p className={styles.note}>
                A year: the series is complete from its first bar. A year and …: reached so far.
                Hover a cell for its source and dates. +1m marks a symbol's 1m bars for 2016 too.
              </p>
            </>
          )}
        </>
      )}
      {marking !== null && status !== undefined && (
        <ConfirmDialog
          title={`Backfill the 1m bars of ${marking.display} to 2016?`}
          message={`About ${formatBytes(marking.minuteBytes ?? 0)} on disk (${formatBytes(status.freeBytes)} free). They download in the background while the backfill runs; unmarking later keeps what is cached.`}
          confirmLabel="Mark for 1m"
          onConfirm={() => {
            mark(marking, true);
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
