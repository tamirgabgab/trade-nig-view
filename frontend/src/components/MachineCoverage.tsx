import { useEffect, useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { isStopped, type JobProgress } from '../api/jobs.ts';
import {
  type Coverage,
  type Followed,
  type FollowedBody,
  measureFollowed,
} from '../api/machine.ts';
import { PlannerProgress } from '../planner/PlannerProgress.tsx';
import type { WatcherSeed } from '../store/uiStore.ts';
import { Button } from './Button.tsx';
import forecast from './ForecastPanel.module.css';
import { MachineCounts } from './MachineCounts.tsx';
import styles from './MachineCoverage.module.css';
import { MachineFollowed } from './MachineFollowed.tsx';
import { symbolName } from './symbolName.ts';

type Side = FollowedBody['side'];
/** A bar replay's bar: nothing after it is counted (null: no replay). */
type Replay = NonNullable<FollowedBody['replay']> | null;

const until = (replay: Replay | undefined) => replay?.time ?? Infinity;

/** What a watcher's own symbols are called (null: it has one). */
const setOf = (scope: WatcherSeed['scope']) =>
  scope.watchlist != null
    ? `the watchlist ${scope.watchlist}`
    : scope.universe === 'trading'
      ? 'the trading universe'
      : scope.universe === 'research'
        ? 'the research universe'
        : null;

/**
 * A state machine over the history (LK15, ADR 0243): how often it reached each state, on the
 * chart's symbol; and, by a button, what followed each on it or on every symbol of the watcher.
 */
export function MachineCoverage({
  symbol,
  of,
  replay,
  coverage,
  scope,
  side: planned,
}: {
  symbol: string;
  /** The machine (null: it is not whole, or its bars are not in). */
  of: FollowedBody['of'] | null;
  replay: Replay;
  /** Its counts on the symbol (null: not counted yet). */
  coverage: Coverage | null;
  scope: WatcherSeed['scope'];
  /** The side its follow-ups take. */
  side: Side;
}) {
  const every = setOf(scope);
  const [all, setAll] = useState(false);
  const [sided, setSide] = useState<Side | null>(null);
  const side = sided ?? planned;
  const [progress, setProgress] = useState<JobProgress | null>(null);
  const [error, setError] = useState<{ asked: FollowedBody; text: string } | null>(null);
  const [found, setFound] = useState<{ asked: FollowedBody; answer: Followed } | null>(null);
  const run = useRef<AbortController | null>(null);
  const [running, setRunning] = useState(false);
  useEffect(
    () => () => {
      run.current?.abort(); // the panel is closed: nobody waits for it
    },
    [],
  );

  const measure = async (asked: FollowedBody) => {
    const next = new AbortController();
    run.current = next;
    setRunning(true);
    setProgress(null);
    setError(null);
    try {
      const answer = await measureFollowed(asked, { signal: next.signal, onProgress: setProgress });
      setFound({ asked, answer });
    } catch (cause) {
      if (!isStopped(cause)) setError({ asked, text: errorText(cause) });
    } finally {
      setRunning(false);
    }
  };
  /** Whether what was asked is of the machine and symbol shown, and saw nothing past a replay's bar. */
  const isThis = (asked: FollowedBody) =>
    JSON.stringify(asked.of) === JSON.stringify(of) &&
    (asked.every || asked.symbol === symbol) &&
    until(asked.replay) <= until(replay);
  const shown = found !== null && isThis(found.asked) ? found : null;
  const name = symbolName(symbol);
  const whose = shown?.asked.every === true ? (every ?? name) : name;

  return (
    <>
      <section className={forecast.section}>
        <h3 className={forecast.heading}>How often</h3>
        {coverage === null ? (
          <p className={forecast.note}>No counts yet.</p>
        ) : (
          <MachineCounts coverage={coverage} of={name} />
        )}
      </section>
      <section className={forecast.section}>
        <h3 className={forecast.heading}>What followed</h3>
        <p className={forecast.note}>
          In at the open after a state is entered, out at the close a number of bars on, as the
          Event study measures it.
        </p>
        <div className={styles.ask}>
          {every !== null && (
            <label className={forecast.field}>
              Symbols
              <select
                value={all ? 'every' : 'one'}
                onChange={(event) => {
                  setAll(event.target.value === 'every');
                }}
              >
                <option value="one">{name}</option>
                <option value="every">All of {every}</option>
              </select>
            </label>
          )}
          <label className={forecast.field}>
            Side
            <select
              value={side}
              onChange={(event) => {
                setSide(event.target.value as Side);
              }}
            >
              <option value="long">Long</option>
              <option value="short">Short</option>
            </select>
          </label>
          <Button
            disabled={running || of === null}
            onClick={() => {
              if (of !== null)
                void measure({ symbol, of, replay, every: all && every !== null, side });
            }}
          >
            Measure what followed
          </Button>
        </div>
        {running && (
          <PlannerProgress
            label="What followed"
            progress={progress}
            onCancel={() => {
              run.current?.abort();
            }}
          />
        )}
        {error !== null && isThis(error.asked) && (
          <p className={forecast.note} role="alert">
            {error.text}
          </p>
        )}
        {found !== null && shown === null && of !== null && !running && (
          <p className={forecast.note}>
            What was measured last is of another machine, symbol or replay bar: measure again.
          </p>
        )}
        {shown !== null && (
          <>
            <p className={forecast.note} role="status">
              {`${shown.asked.side === 'long' ? 'Long' : 'Short'} on ${whose}:`}
            </p>
            <MachineFollowed found={shown.answer} of={whose} />
          </>
        )}
      </section>
    </>
  );
}
