import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';

import { DEFAULT_COSTS } from '../api/backtest.ts';
import { errorText } from '../api/client.ts';
import {
  deletePracticeSession,
  usePractice,
  usePracticeSessions,
  type PracticeQuery,
} from '../api/practice.ts';
import { ConfirmDialog } from './ConfirmDialog.tsx';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { usePracticeStore } from '../store/practiceStore.ts';
import styles from './BacktestPanel.module.css';
import { EquityChart } from './EquityChart.tsx';
import f from './ForecastPanel.module.css';
import { datesIn } from './calendar.ts';
import { EventTime } from './EventTime.tsx';
import { formatBarTime } from './formatClock.ts';
import { formatFraction } from './formatNumber.ts';
import { MetricsTable } from './MetricsTable.tsx';
import { symbolName } from './symbolName.ts';
import { TradesTable } from './TradesTable.tsx';
import { usePracticeQuery } from './usePracticeQuery.ts';

const when = (t: string | number, zone: string) =>
  typeof t === 'number' ? formatBarTime(t, zone) : datesIn(t);

/**
 * The Practice tab (B6): while practising, your equity against buy-and-hold and your trades so far
 * (the strategy stays hidden); once ended, you against the strategy and buy-and-hold over the same
 * bars; and the kept sessions, each to show again or delete.
 */
export function PracticeResults({ height, zone }: { height: number; zone: string }) {
  const session = usePracticeStore((s) => s.session);
  const shown = usePracticeStore((s) => s.shown);
  const { show } = usePracticeStore.getState();
  const running = usePracticeQuery();
  const query: PracticeQuery | null = session !== null ? running : shown;
  const result = usePractice(query);
  const sessions = usePracticeSessions();
  const client = useQueryClient();
  const [failed, setFailed] = useState<string | null>(null);
  /** The sessions being deleted (each held until its request ends). */
  const [deleting, setDeleting] = useState<ReadonlySet<string>>(new Set());
  /** The session whose Delete waits for its confirmation. */
  const [asking, setAsking] = useState<{ id: string; name: string } | null>(null);
  const list = useRef<HTMLTableElement>(null);
  const remove = (id: string, revision: number) => {
    setFailed(null);
    setDeleting((d) => new Set(d).add(id));
    void deletePracticeSession(id, revision)
      .catch((e: unknown) => {
        setFailed(errorText(e));
      })
      .then(() => client.invalidateQueries({ queryKey: ['practice-sessions'] }))
      .finally(() => {
        setDeleting((d) => {
          const left = new Set(d);
          left.delete(id);
          return left;
        });
      });
  };
  const r = result.data;
  const capital = query?.settings.capital ?? 100_000;

  return (
    <>
      {session !== null && query === null && (
        <p className={f.note} role="status">
          Step forward: an order fills at the next bar&apos;s open, and the results start there.
        </p>
      )}
      {result.isFetching && r === undefined && (
        <p className={f.note} role="status">
          Running your orders…
        </p>
      )}
      {result.isError && (
        <p className={styles.error} role="alert">
          {errorText(result.error)}
        </p>
      )}
      {r !== undefined && query !== null && (
        <>
          <EquityChart
            time={r.time}
            equity={r.equity}
            held={r.buy_and_hold_equity}
            split={null}
            capital={capital}
            height={height - 40}
            zone={zone}
            label="You"
          />
          {r.unsized > 0 && (
            <p className={styles.error} role="alert">
              {r.unsized} {r.unsized === 1 ? 'order' : 'orders'} opened nothing: no size (a fixed
              risk needs a Stop %; a volatility target or a VaR cap needs its history first).
            </p>
          )}
          {typeof r.halt_note === 'string' && (
            <p className={f.note} role="status">
              Trading halts: {r.halt_note}.
            </p>
          )}
          <p className={f.note}>
            {symbolName(r.symbol)} · {r.interval} · {r.bars} bars from {when(query.start, zone)}
            {session !== null
              ? ': each order fills at the next bar’s open. The strategy stays hidden until End practice.'
              : ': you, the strategy in the tab and buy-and-hold over the same bars, net of the same costs.'}
          </p>
          <div className={styles.columns}>
            {r.strategy === null || r.strategy === undefined ? (
              <MetricsTable label="Practice" name="You" strategy={r.you} held={r.buy_and_hold} />
            ) : (
              <MetricsTable
                label="Practice"
                you={r.you}
                strategy={r.strategy}
                held={r.buy_and_hold}
              />
            )}
            <TradesTable
              trades={r.trades}
              zone={zone}
              onPick={(t) => {
                useChartDataStore.getState().focusBar(t.entry_time);
              }}
            />
          </div>
        </>
      )}
      {failed !== null && (
        <p className={styles.error} role="alert">
          {failed}
        </p>
      )}
      {session === null && (sessions.data ?? []).length > 0 && (
        <table
          ref={list}
          className={`${f.table} ${styles.wide}`}
          aria-label="Practice sessions"
          tabIndex={-1}
        >
          <thead>
            <tr>
              <th scope="col">Kept</th>
              <th scope="col">Symbol</th>
              <th scope="col">Bars</th>
              <th scope="col">You</th>
              <th scope="col">Strategy</th>
              <th scope="col">Buy &amp; hold</th>
              <th scope="col">Trades</th>
              <th scope="col" />
            </tr>
          </thead>
          <tbody>
            {(sessions.data ?? []).map(({ id, session: s }) => (
              <tr key={id}>
                <td>
                  <EventTime time={Date.parse(s.saved_at) / 1000} />
                </td>
                <th scope="row">{symbolName(s.request.symbol)}</th>
                <td>
                  {when(s.first, zone)} to {when(s.last, zone)}
                </td>
                <td>{formatFraction(s.you.total_return)}</td>
                <td>{formatFraction(s.strategy.total_return)}</td>
                <td>{formatFraction(s.buy_and_hold.total_return)}</td>
                <td>{s.you.trades}</td>
                <td>
                  <button
                    type="button"
                    className={styles.pick}
                    onClick={() => {
                      show({ ...s.request, settings: { ...DEFAULT_COSTS, ...s.request.settings } });
                    }}
                  >
                    Show
                  </button>
                  <button
                    type="button"
                    className={styles.pick}
                    disabled={deleting.has(id)}
                    onClick={() => {
                      setAsking({
                        id,
                        name: `${symbolName(s.request.symbol)} · ${s.request.interval}, ${when(s.first, zone)} to ${when(s.last, zone)}`,
                      });
                    }}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {asking !== null && (
        <ConfirmDialog
          title="Delete practice session"
          message={`${asking.name}: the session and its results are deleted for good.`}
          confirmLabel="Delete session"
          onConfirm={() => {
            // The revision as it is now: the list may have reloaded while the dialog was open.
            const row = sessions.data?.find((x) => x.id === asking.id);
            if (row !== undefined) remove(row.id, row.revision);
            setAsking(null);
            // The Delete button is held while its request runs: the focus waits on the list.
            list.current?.focus();
          }}
          onCancel={() => {
            setAsking(null);
          }}
        />
      )}
    </>
  );
}
