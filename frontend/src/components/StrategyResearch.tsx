import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import type { BacktestQuery } from '../api/backtest.ts';
import { errorText } from '../api/client.ts';
import {
  runResearch,
  saveResearch,
  type ResearchQuery,
  type ResearchResult,
} from '../api/research.ts';
import { useWatchlists } from '../api/watchlists.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import f from './ForecastPanel.module.css';
import { ResearchView } from './ResearchView.tsx';
import styles from './StrategyPanel.module.css';

/**
 * "Research" under a backtest (C2, ADR 0040): the same run, then the strategy at other costs,
 * with each number moved, on the other symbols of the watchlist open in the app (cached bars
 * only), by market regime and against shuffled copies of the symbol. Saved in a list of its own.
 */
export function StrategyResearch({ query }: { query: BacktestQuery }) {
  const lists = useWatchlists().data ?? [];
  const active = useWatchlistStore((s) => s.active);
  const from = useStrategyStore((s) => s.current?.name) ?? 'Research';
  const client = useQueryClient();
  /** The research shown, with the request it was run with (saved and explained as one). */
  const [shown, setShown] = useState<{ request: ResearchQuery; result: ResearchResult } | null>(
    null,
  );
  /** Where it was saved last: saving again under that name replaces it. */
  const [saved, setSaved] = useState<{ name: string; revision: number } | null>(null);
  const [explanation, setExplanation] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [message, setMessage] = useState<string | null>(null);
  const watchlist = lists.find((w) => w.name === active) ?? lists[0];
  const symbols = watchlist?.sections.flatMap((s) => s.symbols) ?? [];

  const run = () => {
    setPending(true);
    setError(null);
    setMessage(null);
    const request = { ...query, symbols };
    runResearch(request).then(
      (r) => {
        setShown({ request, result: r });
        setSaved(null);
        setExplanation(null);
        setName(`${from} on ${r.symbol}`.slice(0, 60));
        setPending(false);
      },
      (e: unknown) => {
        setError(errorText(e));
        setPending(false);
      },
    );
  };

  const save = () => {
    const as = name.trim();
    if (shown === null || as === '') return;
    const revision = saved?.name === as ? saved.revision : 0;
    saveResearch(as, revision, { ...shown, explanation }).then(
      (next) => {
        setSaved({ name: as, revision: next });
        setMessage(`Saved as “${as}”.`);
        void client.invalidateQueries({ queryKey: ['research'] });
      },
      (e: unknown) => {
        setMessage(errorText(e));
      },
    );
  };

  return (
    <div className={f.section}>
      <h3 className={f.heading}>Research</h3>
      <div className={styles.actions}>
        <button type="button" className={f.button} disabled={pending} onClick={run}>
          Research
        </button>
        <span className={f.note}>
          Costs, variations, {watchlist?.name ?? 'the watchlist'} ({symbols.length} symbols, cached
          bars), regimes and luck: seconds.
        </span>
      </div>
      {pending && (
        <p className={f.note} role="status">
          Researching: tens of runs…
        </p>
      )}
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      {shown !== null && (
        <>
          <ResearchView
            result={shown.result}
            strategy={shown.request.strategy}
            explanation={explanation}
            onExplained={setExplanation}
          />
          <div className={styles.actions}>
            <label className={f.field}>
              Research name
              <input
                className={f.input}
                style={{ width: 200 }}
                value={name}
                maxLength={60}
                onChange={(event) => {
                  setName(event.target.value);
                }}
              />
            </label>
            <button type="button" className={f.button} onClick={save}>
              Save research
            </button>
          </div>
          {message !== null && (
            <p className={f.note} role="status">
              {message}
            </p>
          )}
        </>
      )}
    </div>
  );
}
