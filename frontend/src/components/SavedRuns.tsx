import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  deleteRun,
  fetchSavedRun,
  keepRun,
  refreshRuns,
  restoreRun,
  useSavedRuns,
  type SavedRunRow,
} from '../api/savedRuns.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Button } from './Button.tsx';
import { formatDay } from './calendar.ts';
import { localDate } from './formatClock.ts';
import f from './ForecastPanel.module.css';
import { direction, format, inColor } from './formatNumber.ts';
import { runTitle } from './runDiff.ts';
import styles from './StrategyPanel.module.css';

const day = (t: string | number) => formatDay(localDate(t, 'UTC'));
const signed = (v: number) => inColor(format(v, 'fraction', { signed: true }));

/**
 * Saved runs (XY2, ADR 0173): every finished backtest, the newest 50, and the ones kept under a
 * name for good. Open one as it was (never run again), keep it, delete it (Undo in the message),
 * or pick two and compare them in the results panel.
 */
export function SavedRuns() {
  const runs = useSavedRuns().data ?? [];
  const client = useQueryClient();
  const { showRun, showCompare } = useStrategyStore.getState();
  const showToast = useUiStore((s) => s.showToast);
  const [picked, setPicked] = useState<number[]>([]);
  const [naming, setNaming] = useState<{ id: number; name: string } | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  if (runs.length === 0) return null;
  const kept = runs.filter((r) => r.kept);
  const listed = [...kept, ...runs.filter((r) => !r.kept)];
  const pair = picked.filter((id) => runs.some((r) => r.id === id));

  const fail = (e: unknown) => {
    setMessage(errorText(e));
  };
  const done = () => {
    setMessage(null);
    void refreshRuns(client);
  };
  const open = (row: SavedRunRow) => {
    fetchSavedRun(client, row.id).then((saved) => {
      setMessage(null);
      showRun({ query: saved.query, split: null, saved: row.id });
    }, fail);
  };
  const keep = (id: number, name: string | null, on: boolean) => {
    keepRun(id, name, on).then(() => {
      setNaming(null);
      done();
    }, fail);
  };
  const remove = (row: SavedRunRow) => {
    deleteRun(row.id).then(() => {
      done();
      showToast(`Deleted the run ${runTitle(row)}.`, () => {
        restoreRun(row.id).then(done, fail);
      });
    }, fail);
  };

  return (
    <div className={f.section}>
      <h3 className={f.heading}>Saved runs</h3>
      <Button
        size="sm"
        disabled={pair.length !== 2}
        title="Pick two runs to compare"
        onClick={() => {
          const [a, b] = pair;
          if (a !== undefined && b !== undefined) showCompare([a, b]);
        }}
      >
        Compare
      </Button>
      <p className={f.note}>
        Every run is saved: the newest 50, and the ones you keep. Pick two to compare.
      </p>
      {message !== null && (
        <p className={styles.error} role="alert">
          {message}
        </p>
      )}
      <div className={f.scroll}>
        <table className={f.table} aria-label="Saved runs">
          <thead>
            <tr>
              <th scope="col">Pick</th>
              <th scope="col">Run</th>
              <th scope="col">Bars</th>
              <th scope="col">Return</th>
              <th scope="col">Buy &amp; hold</th>
              <th scope="col">Ran</th>
              <th scope="col">Actions</th>
            </tr>
          </thead>
          <tbody>
            {listed.map((row) => {
              const s = row.summary;
              const title = runTitle(row);
              const named = `run ${String(row.id)}, ${title}`;
              return (
                <tr key={row.id}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`Pick ${named}`}
                      checked={pair.includes(row.id)}
                      onChange={(event) => {
                        const on = event.target.checked;
                        setPicked(
                          on ? [...pair, row.id].slice(-2) : pair.filter((id) => id !== row.id),
                        );
                      }}
                    />
                  </td>
                  <th scope="row">
                    {naming?.id === row.id ? (
                      <input
                        aria-label="Run name"
                        value={naming.name}
                        maxLength={80}
                        autoFocus
                        onChange={(event) => {
                          setNaming({ id: row.id, name: event.target.value });
                        }}
                        onKeyDown={(event) => {
                          if (event.key === 'Enter') {
                            event.preventDefault(); // Ctrl+Enter here names the run, and runs none.
                            keep(row.id, naming.name, true);
                          }
                          if (event.key === 'Escape') setNaming(null);
                        }}
                      />
                    ) : (
                      <>
                        {title}
                        {row.kept && <span className={f.note}> · kept</span>}
                      </>
                    )}
                  </th>
                  <td>
                    {day(s.first)}–{day(s.last)}
                  </td>
                  <td data-dir={direction(s.total_return)}>{signed(s.total_return)}</td>
                  <td data-dir={direction(s.buy_and_hold_return)}>
                    {signed(s.buy_and_hold_return)}
                  </td>
                  <td>{formatDay(row.ran_at.slice(0, 10))}</td>
                  <td>
                    <span className={styles.rowActions}>
                      <Button
                        size="sm"
                        aria-label={`Open ${named}`}
                        onClick={() => {
                          open(row);
                        }}
                      >
                        Open
                      </Button>
                      {naming?.id === row.id ? (
                        <Button
                          size="sm"
                          onClick={() => {
                            keep(row.id, naming.name, true);
                          }}
                        >
                          Keep
                        </Button>
                      ) : row.kept ? (
                        <Button
                          size="sm"
                          title="Back among the newest 50 (it loses its name)"
                          onClick={() => {
                            keep(row.id, null, false);
                          }}
                        >
                          Unkeep
                        </Button>
                      ) : (
                        <Button
                          size="sm"
                          title="Keep it for good, under a name"
                          onClick={() => {
                            setNaming({ id: row.id, name: s.strategy });
                          }}
                        >
                          Keep
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="danger"
                        aria-label={`Delete ${named}`}
                        onClick={() => {
                          remove(row);
                        }}
                      >
                        Delete
                      </Button>
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
