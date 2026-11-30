import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import type { BacktestQuery } from '../api/backtest.ts';
import { errorText } from '../api/client.ts';
import { runResearch, saveResearch, useResearchList, type SavedResearch } from '../api/research.ts';
import { activeWatchlist, useWatchlists } from '../api/watchlists.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { LearnLink } from './LearnLink.tsx';
import f from './ForecastPanel.module.css';
import { ResearchView } from './ResearchView.tsx';
import styles from './StrategyPanel.module.css';

/**
 * "Research" under a backtest (C2, ADR 0041): the same run, then the strategy at other costs,
 * with each number moved, on the other symbols of the watchlist open in the app (cached bars
 * only), by market regime and against shuffled copies of the symbol. Saved in a list of its own.
 */
export function StrategyResearch({ query }: { query: BacktestQuery }) {
  const watchlist = activeWatchlist(
    useWatchlists().data ?? [],
    useWatchlistStore((s) => s.active),
  );
  const taken = useResearchList().data ?? [];
  const from = useStrategyStore((s) => s.current?.name) ?? 'Research';
  const client = useQueryClient();
  /** The research shown: the request it was run with, its result and Claude's reading. */
  const [research, setResearch] = useState<SavedResearch | null>(null);
  /** Researches run: each result gets a view of its own (its explanation, usage, pending). */
  const [runs, setRuns] = useState(0);
  /** Where it was saved last: saving again under that name replaces it. */
  const [saved, setSaved] = useState<{ name: string; revision: number } | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [message, setMessage] = useState<string | null>(null);
  const symbols = watchlist?.sections.flatMap((s) => s.symbols) ?? [];

  const run = () => {
    setPending(true);
    setError(null);
    setMessage(null);
    const request = { ...query, symbols };
    runResearch(request)
      .then(
        (result) => {
          setResearch({ request, result, explanation: null });
          setRuns((n) => n + 1);
          setSaved(null);
          setName(`${from} on ${result.symbol}`.slice(0, 60));
        },
        (e: unknown) => {
          setError(errorText(e));
        },
      )
      .finally(() => {
        setPending(false);
      });
  };

  const save = () => {
    const as = name.trim();
    if (research === null || as === '') return;
    const revision = saved?.name === as ? saved.revision : 0;
    if (revision === 0 && taken.some((r) => r.name === as)) {
      setMessage(`There is a research “${as}”: choose another name.`);
      return;
    }
    saveResearch(as, revision, research).then(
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
          bars), regimes and luck: seconds.{' '}
          <LearnLink target="backtesting-honestly">Backtesting honestly</LearnLink>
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
      {research !== null && (
        <>
          <ResearchView
            key={runs}
            result={research.result}
            strategy={research.request.strategy}
            explanation={research.explanation ?? null}
            onExplained={(explanation) => {
              // Only for the research it explained: another one may have been run since.
              setResearch((r) => (r?.result === research.result ? { ...r, explanation } : r));
            }}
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
