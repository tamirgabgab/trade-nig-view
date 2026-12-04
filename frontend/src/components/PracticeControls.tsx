import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { savePractice, usePractice } from '../api/practice.ts';
import { useChartStore } from '../store/chartStore.ts';
import { usePracticeStore } from '../store/practiceStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { formatFraction } from './formatNumber.ts';
import styles from './ReplayBar.module.css';
import { usePracticeQuery } from './usePracticeQuery.ts';
import { NumberInput } from './NumberInput.tsx';

/**
 * Practice mode in the replay bar (B6): trade by hand from the bar shown. Buy goes long (out of a
 * short first), Sell goes short, Close goes flat; each fills at the next bar's open with the tab's
 * capital, costs and size, a buy or a sell with the stop in the field (% from its fill). The
 * strategy's signals and trades stay hidden until End practice, which compares and keeps it.
 */
export function PracticeControls() {
  const session = usePracticeStore((s) => s.session);
  const stopPct = usePracticeStore((s) => s.stopPct);
  const { begin, order, setStop, show } = usePracticeStore.getState();
  const cursor = useReplayStore((s) => s.cursor);
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const strategy = useStrategyStore((s) => s.current?.strategy);
  const capital = useStrategyStore((s) => s.settings.capital);
  const query = usePracticeQuery();
  const result = usePractice(query).data;
  const client = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  /** End practice is saving: a second click would keep the practice twice. */
  const [ending, setEnding] = useState(false);
  if (cursor === null) return null;
  const open = () => {
    const { setResultsOpen, setResultsTab } = useStrategyStore.getState();
    setResultsTab('practice');
    setResultsOpen(true);
  };

  if (session === null) {
    return (
      <button
        type="button"
        className={styles.action}
        disabled={strategy === undefined}
        title={
          strategy === undefined
            ? 'Choose a strategy in the Strategy tab first: its size and costs, and the comparison'
            : 'Trade by hand from this bar'
        }
        onClick={() => {
          begin({ symbol, interval, start: cursor });
          open();
        }}
      >
        Practice
      </button>
    );
  }

  const end = () => {
    if (query === null) return;
    const final = { ...query, cursor, compare: true };
    setError(null);
    setEnding(true);
    savePractice(final)
      .then(
        () => {
          show(final);
          open();
          void client.invalidateQueries({ queryKey: ['practice-sessions'] });
        },
        (e: unknown) => {
          setError(errorText(e));
        },
      )
      .finally(() => {
        setEnding(false);
      });
  };
  const last = result?.trades.at(-1);
  const total = result === undefined ? null : (result.equity.at(-1) ?? capital) / capital - 1;
  // A buy while long (a sell while short) would change nothing: not even its stop.
  const holding = result?.open_at_end === true ? last?.side : undefined;

  return (
    <>
      {(['buy', 'sell', 'close'] as const).map((action) => (
        <button
          key={action}
          type="button"
          className={styles.action}
          disabled={
            (action === 'buy' && holding === 'long') || (action === 'sell' && holding === 'short')
          }
          onClick={() => {
            order(cursor, action);
          }}
        >
          {{ buy: 'Buy', sell: 'Sell', close: 'Close' }[action]}
        </button>
      ))}
      <label className={styles.stop}>
        Stop
        <NumberInput
          aria-label="Stop %"
          unit="%"
          min={0}
          max={100}
          step={0.5}
          value={stopPct ?? ''}
          onChange={(event) => {
            const v = Number(event.target.value);
            setStop(event.target.value !== '' && v > 0 && v <= 100 ? v : null);
          }}
        />
      </label>
      <span className={styles.cursor} role="status" aria-label="Your practice">
        {total === null
          ? ''
          : `You ${formatFraction(total)}${result?.open_at_end === true && last !== undefined ? `, ${last.side}` : ', flat'}`}
      </span>
      <button
        type="button"
        className={styles.action}
        disabled={query === null || ending}
        title={
          query === null
            ? 'Step forward a bar first (and keep a strategy in the Strategy tab: the comparison)'
            : 'Compare with the strategy and buy-and-hold, and keep the practice'
        }
        onClick={end}
      >
        End practice
      </button>
      {error !== null && (
        <span className={styles.error} role="alert">
          {error}
        </span>
      )}
    </>
  );
}
