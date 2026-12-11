import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { retryFailed } from '../api/backtest.ts';
import {
  METRICS,
  SWEEP_POINTS,
  WALK_POINTS,
  axisCount,
  luckKey,
  sweepKey,
  useNumbers,
  walkKey,
  type Axis,
  type Metric,
  type NumberOut,
} from '../api/evaluate.ts';
import type { Strategy } from '../api/strategies.ts';
import { familyParams, resamples, withCalc } from '../api/calc.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { LearnLink } from './LearnLink.tsx';
import f from './ForecastPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './StrategyPanel.module.css';
import { useChartSignals } from './useChartSignals.ts';
import { Button } from './Button.tsx';

/** A number moved by `step` (a fraction of it), as the backend moves it. */
function moved(n: NumberOut, step: number): number {
  const v = n.integer ? Math.round(n.base * (1 + step)) : n.base * (1 + step);
  return Math.min(Math.max(v, n.min ?? -Infinity), n.max ?? Infinity);
}

/** An axis from half the number to one and a half times it, in about ten steps. */
function defaultAxis(n: NumberOut): Axis {
  // A negative number moves the other way: its -50% is the larger value.
  const [min, max] = [moved(n, -0.5), moved(n, 0.5)].sort((a, b) => a - b) as [number, number];
  const tenth = (max - min) / 10;
  // eslint-disable-next-line no-restricted-syntax -- rounds the step value (an input), not display
  const step = n.integer ? Math.max(1, Math.round(tenth)) : Number(tenth.toPrecision(2)) || 1;
  return { path: n.path, min, max, step };
}

/**
 * The Evaluate section (P4 B4, ADR 0047): luck against skill for the strategy in the tab, on the
 * backtest's symbol, dates and costs. A sweep moves one or two numbers over a grid on the same
 * bars; a walk-forward chooses the best point in each window from the years before it and trades
 * the next one; the luck check redraws the backtest's trades and bars. The results open under the
 * chart; every point is counted among the trials of the rules on the symbol.
 */
export function StrategyEvaluate({ strategy }: { strategy: Strategy }) {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const { onDecision } = useChartSignals();
  const range = useStrategyStore((s) => s.current?.range) ?? { start: null, until: null };
  const name = useStrategyStore((s) => s.current?.name) ?? 'Strategy';
  const settings = useStrategyStore((s) => s.settings);
  const numbers = useNumbers(strategy);
  const known = numbers.data ?? [];
  const [picked, setPicked] = useState<[Axis | null, Axis | null]>([null, null]);
  const [metric, setMetric] = useState<Metric>('sharpe');
  const [inside, setInside] = useState(3);
  const [outside, setOutside] = useState(1);
  const [anchored, setAnchored] = useState(false);
  // A pick of a number the strategy no longer has (it was edited) is dropped.
  const has = (a: Axis | null): a is Axis =>
    a !== null && known.some((n) => n.path.join() === a.path.join());
  const first = known[0];
  const a0 = has(picked[0]) ? picked[0] : first === undefined ? null : defaultAxis(first);
  const a1 = has(picked[1]) && picked[1].path.join() !== a0?.path.join() ? picked[1] : null;
  const axes = [a0, a1].filter((a) => a !== null);
  const points = axes.reduce((n, a) => n * axisCount(a), 1);

  const setAxis = (i: number, axis: Axis | null) => {
    setPicked(i === 0 ? [axis, a1] : [a0, axis]);
  };
  const base = () => ({
    symbol,
    interval: onDecision ? interval : null,
    strategy,
    settings: withCalc(settings),
    ...range,
  });
  const ready = { axes, metric, name: name.slice(0, 60) };
  const { showSweep, showWalk, showLuck } = useStrategyStore.getState();
  const client = useQueryClient();

  return (
    <div className={f.section}>
      {[0, 1].map((i) => {
        const axis = axes[i] ?? null;
        const n = known.find((k) => axis !== null && k.path.join() === axis.path.join());
        if (i === 1 && axes.length === 0) return null;
        return (
          <div key={i} className={styles.actions}>
            <label className={f.field}>
              {i === 0 ? 'Number' : 'Second number'}
              <select
                value={n === undefined ? '' : n.path.join()}
                onChange={(event) => {
                  const k = known.find((x) => x.path.join() === event.target.value);
                  setAxis(i, k === undefined ? null : defaultAxis(k));
                }}
              >
                {i === 1 && <option value="">None</option>}
                {known
                  .filter((k) => i === 0 || k.path.join() !== axes[0]?.path.join())
                  .map((k) => (
                    <option key={k.path.join()} value={k.path.join()}>
                      {k.what} ({k.base})
                    </option>
                  ))}
              </select>
            </label>
            {axis !== null &&
              (['min', 'max', 'step'] as const).map((key) => (
                <NumberField
                  key={key}
                  label={{ min: 'Min', max: 'Max', step: 'Step' }[key]}
                  value={axis[key]}
                  min={key === 'step' ? undefined : -1e12}
                  above={key === 'step' ? 0 : undefined}
                  max={1e12}
                  step={n?.integer === true ? 1 : 0.01}
                  onCommit={(v) => {
                    setAxis(i, { ...axis, [key]: v });
                  }}
                />
              ))}
          </div>
        );
      })}
      <div className={styles.actions}>
        <label className={f.field}>
          Best by
          <select
            value={metric}
            onChange={(event) => {
              setMetric(event.target.value as Metric);
            }}
          >
            {METRICS.map(([m, label]) => (
              <option key={m} value={m}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <NumberField
          label="In sample, years"
          value={inside}
          min={0.25} /* 0.25 years at least, as the backend */
          max={50}
          step={0.5}
          onCommit={setInside}
        />
        <NumberField
          label="Out of sample, years"
          value={outside}
          min={0.1}
          max={20}
          step={0.5}
          onCommit={setOutside}
        />
        <label className={f.check}>
          <input
            type="checkbox"
            checked={anchored}
            onChange={(event) => {
              setAnchored(event.target.checked);
            }}
          />
          Anchored
        </label>
      </div>
      <div className={styles.actions}>
        <Button
          size="sm"
          disabled={axes.length === 0 || points > SWEEP_POINTS}
          onClick={() => {
            const sweep = { ...base(), ...ready, ...familyParams() };
            retryFailed(client, sweepKey(sweep));
            showSweep(sweep);
          }}
        >
          Sweep
        </Button>
        <Button
          size="sm"
          disabled={points > WALK_POINTS || numbers.data === undefined}
          onClick={() => {
            const walk = {
              ...base(),
              ...ready,
              in_sample_years: inside,
              out_of_sample_years: outside,
              anchored,
            };
            retryFailed(client, walkKey(walk));
            showWalk(walk);
          }}
        >
          Walk-forward
        </Button>
        <Button
          size="sm"
          onClick={() => {
            const luck = { ...base(), ...resamples(), ...familyParams() };
            retryFailed(client, luckKey(luck));
            showLuck(luck);
          }}
        >
          Luck &amp; skill
        </Button>
      </div>
      <p className={f.note}>
        {`${String(points)} ${points === 1 ? 'point' : 'points'}. A sweep runs each on the same bars (${String(SWEEP_POINTS)} at most); a walk-forward picks one per window on the years before and trades the next (${String(WALK_POINTS)} at most). Every point counts as a trial of these rules on ${symbol}; the chosen one is saved as an idea. `}
        <LearnLink target="backtesting-honestly#overfitting">Why the trials count</LearnLink>
      </p>
    </div>
  );
}
