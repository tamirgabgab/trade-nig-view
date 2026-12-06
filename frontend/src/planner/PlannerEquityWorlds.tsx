import { useState } from 'react';

import { isRecord } from '../api/client.ts';
import { isStopped } from '../api/jobs.ts';
import {
  parseEquityWorlds,
  runEquityWorlds,
  runMarket,
  type EquityWorlds,
} from '../api/planner.ts';
import { Button } from '../components/Button.tsx';
import { Card } from '../components/Card.tsx';
import panel from '../components/IndicatorSettingsPanel.module.css';
import {
  BLOCK_MAX,
  MEAN_MAX,
  MEAN_MIN,
  RUNS_MAX,
  RUNS_MIN,
  SAVINGS_MAX,
  SD_MAX,
  useEquityStore,
  YEARS_MAX,
  type WorldsMethod,
  type WorldsMode,
} from '../store/equityStore.ts';
import { EQUITY_WORLDS_KEY } from '../store/browserStore.ts';
import { toMarketRequest, usePlannerStore } from '../store/plannerStore.ts';
import { worldsRequest } from './equityPlan.ts';
import styles from './Planner.module.css';
import { PlannerEquityWorldsResults } from './PlannerEquityWorldsResults.tsx';
import { PlannerField } from './PlannerField.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerProgress } from './PlannerProgress.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { useJob } from './useJob.ts';

const MODE_NAMES: readonly (readonly [WorldsMode, string])[] = [
  ['simulate', 'Simulated worlds (history, then drawn)'],
  ['history', 'Every start of history'],
];
const METHOD_NAMES: readonly (readonly [WorldsMethod, string])[] = [
  ['bootstrap', 'Block bootstrap (history in blocks)'],
  ['model', 'A model (correlated lognormals)'],
];

/** The last result and the request it answered, kept in the browser (the user's answer). */
const SAVED = EQUITY_WORLDS_KEY;
interface Shown {
  key: string;
  result: EquityWorlds;
}

function loadSaved(): Shown | null {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(SAVED) ?? 'null');
    if (!isRecord(saved) || typeof saved['key'] !== 'string') return null;
    return { key: saved['key'], result: parseEquityWorlds(saved['result']) };
  } catch {
    return null;
  }
}

function save(shown: Shown) {
  try {
    localStorage.setItem(SAVED, JSON.stringify(shown));
  } catch {
    // A full or blocked storage keeps the result for this visit only.
  }
}

/**
 * The Equity tab's Worlds (ES5, ADR 0116): both plans over every start of history or over
 * simulated worlds, hold against diversify, and the concentration in the employer's stock; run
 * in the background (M8) with its progress and a way to stop it.
 */
export function PlannerEquityWorlds() {
  const data = useEquityStore();
  const w = data.worlds;
  const set = data.updateWorlds;
  const request = worldsRequest(data, new Date().getFullYear());
  const key = typeof request === 'string' ? null : JSON.stringify(request);
  const job = useJob('equity-worlds', 'Equity worlds', 'equity');
  const [shown, setShown] = useState(loadSaved);
  const [run, setRun] = useState(0);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [market, setMarket] = useState<string | null>(null);
  const simulate = w.mode === 'simulate';

  const start = async () => {
    if (typeof request === 'string' || key === null) return;
    setRunning(true);
    setError(null);
    let ok = false;
    try {
      const next = { key, result: await runEquityWorlds(request, job.watch()) };
      setShown(next);
      setRun((n) => n + 1);
      save(next);
      ok = true;
    } catch (cause) {
      if (!isStopped(cause)) setError(cause instanceof Error ? cause.message : 'The run failed');
    } finally {
      setRunning(false);
      job.finish(ok);
    }
  };
  // The Market tab's plan as it is now: what it would leave today, after its tax.
  const fromMarket = async () => {
    setMarket(null);
    try {
      // Without the Equity tab's own sales, which these worlds already hold.
      const form = { ...usePlannerStore.getState().form, equity: false };
      const result = await runMarket(toMarketRequest(form));
      set({ savings: Math.max(0, Math.round(result.summary.net_value)) });
    } catch (cause) {
      setMarket(cause instanceof Error ? cause.message : 'The Market plan could not be run');
    }
  };

  return (
    <Card title="Hold or diversify" className={styles.section}>
      <p className={styles.note}>
        Both plans over many histories: hold every lot, or sell each one by its plan’s rule and put
        the money in the index. The result is a spread, not one number.
      </p>
      <div className={styles.grid}>
        <PlannerSelect
          className={styles.wide}
          label="Worlds from"
          value={w.mode}
          options={MODE_NAMES}
          onChange={(mode) => {
            set({ mode });
          }}
        />
        <PlannerField
          label="Years from the plans’ start"
          kind="count"
          value={w.years}
          min={1}
          max={YEARS_MAX}
          onChange={(years) => {
            set({ years });
          }}
        />
        <PlannerField
          label="Other savings ₪ today"
          text="Other savings today"
          unit="₪"
          kind="money"
          value={w.savings}
          max={SAVINGS_MAX}
          step={10_000}
          onChange={(savings) => {
            set({ savings });
          }}
        />
        <Button size="sm" onClick={() => void fromMarket()}>
          From the Market plan
        </Button>
        {simulate && (
          <>
            <PlannerSelect
              className={styles.wide}
              label="Drawn months"
              value={w.method}
              options={METHOD_NAMES}
              onChange={(method) => {
                set({ method });
              }}
            />
            <PlannerField
              label="Worlds"
              kind="count"
              value={w.runs}
              min={RUNS_MIN}
              max={RUNS_MAX}
              step={100}
              onChange={(runs) => {
                set({ runs });
              }}
            />
            <PlannerField
              label="Seed"
              kind="count"
              value={w.seed}
              max={Number.MAX_SAFE_INTEGER}
              onChange={(seed) => {
                set({ seed });
              }}
            />
            {w.method === 'bootstrap' ? (
              <PlannerField
                label="Block length (months)"
                kind="count"
                value={w.blockMonths}
                min={1}
                max={BLOCK_MAX}
                onChange={(blockMonths) => {
                  set({ blockMonths });
                }}
              />
            ) : (
              <>
                <label className={panel.check}>
                  <input
                    type="checkbox"
                    checked={w.estimate}
                    onChange={(event) => {
                      set({ estimate: event.target.checked });
                    }}
                  />
                  The stock: the index’s mean, its own volatility
                </label>
                <PlannerField
                  label="Stock mean % a year"
                  text="Stock mean, a year"
                  unit="%"
                  value={w.meanPct}
                  min={MEAN_MIN}
                  max={MEAN_MAX}
                  step={0.5}
                  disabled={w.estimate}
                  onChange={(meanPct) => {
                    set({ meanPct });
                  }}
                />
                <PlannerField
                  label="Stock volatility % a year"
                  text="Stock volatility, a year"
                  unit="%"
                  value={w.sdPct}
                  max={SD_MAX}
                  step={0.5}
                  disabled={w.estimate}
                  onChange={(sdPct) => {
                    set({ sdPct });
                  }}
                />
              </>
            )}
          </>
        )}
      </div>
      {market !== null && (
        <p className={styles.note} role="alert">
          The Market plan could not be run: {market}
        </p>
      )}
      <p className={styles.note}>
        {simulate
          ? 'Each world is history until the last bar, then drawn months of the stock, the index, the dollar and the CPI together. Its CPI moves the later years’ tax tables.'
          : 'The plans moved by whole months over the shared history, each start in its own years.'}{' '}
        The other savings grow with the index.
      </p>
      {typeof request === 'string' ? (
        <p className={styles.note}>{request}</p>
      ) : running ? (
        <PlannerProgress label="Worlds" progress={job.progress} onCancel={job.cancel} />
      ) : (
        <Button variant="primary" onClick={() => void start()}>
          Run the worlds
        </Button>
      )}
      {error !== null && (
        <p className={styles.note} role="alert">
          The worlds could not be run: {error}
        </p>
      )}
      {shown !== null && (
        <>
          {shown.key !== key && (
            <p className={styles.warning}>
              The fields changed since this run: run the worlds again to update it.
            </p>
          )}
          <PlannerEquityWorldsResults result={shown.result} run={run} />
        </>
      )}
      <PlannerLearn page="simulated-worlds">Simulated worlds</PlannerLearn>
    </Card>
  );
}
