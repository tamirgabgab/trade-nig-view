import { useState } from 'react';

import { isIntraday, type Interval } from '../api/bars.ts';
import { useExits, type ExitsQuery } from '../api/tradeExits.ts';
import type { Anchor, Drawing } from '../drawings/types.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { Button } from './Button.tsx';
import { EXIT_DEFAULTS, RULES, flatByOf, type ExitDefaults } from './exitRulesView.ts';
import styles from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import { pct2 as pct, rMultiple as r } from './formatStats.ts';
import { useDebounced } from './lab/useDebounced.ts';
import { MyDefaultButtons } from './MyDefaultButtons.tsx';
import { NumberField } from './NumberField.tsx';
import { SETUP_DEFAULTS } from './setupHistoryView.ts';

interface Props {
  drawn: Drawing;
  entry: Anchor;
  target: Anchor;
  stop: Anchor;
  symbol: string;
  interval: Interval;
  adjusted: boolean;
  cursor: number | null;
  decimals: number;
}

/** The stop and target "From history": the last Run's MAE and MFE quantiles in its own R (the
 *  drawing as it ran), so applying them twice moves nothing; or why there are none. */
function fromHistory(
  run: ReturnType<typeof useSetupRun.getState>['runs'][string] | undefined,
  { symbol, interval, entry, target }: Pick<Props, 'symbol' | 'interval' | 'entry' | 'target'>,
): { stop: number; target: number } | string {
  const sign = Math.sign(target.price - entry.price);
  if (run === undefined || run.symbol !== symbol || run.interval !== interval)
    return 'Run the History tab first: its firings’ excursions are what this rule reads.';
  if (run.entry !== entry.price || Math.sign(run.target - run.entry) !== sign)
    return 'The entry moved since the History tab’s Run: Run it again.';
  const { stop_r: stopR, target_r: targetR } = run.levels;
  if (stopR === null || targetR === null)
    return 'The Run had no winner: there is no MAE to set the stop beyond.';
  const risk = Math.abs(run.entry - run.stop);
  return { stop: run.entry - sign * stopR * risk, target: run.entry + sign * targetR * risk };
}

/**
 * The Plan tab's exit rules (DT3, ADR 0124): a stop from a rule (the opening range, %, K × ATR, the
 * History tab's MAE) and a target as R, on the symbol's tick; Apply moves the drawing's points
 * once. Every refusal comes with its fix. A plan, not a guarantee.
 */
export function ExitRulesForm(props: Props) {
  const { drawn, entry, target, stop, symbol, interval, adjusted, cursor, decimals } = props;
  const update = useDrawingStore((s) => s.update);
  const clock = useSettingsStore((s) => s.sessionClock);
  const knobs = useSettingsStore((s) => s.exits);
  const mine = useMyDefaults((s) => s.exits);
  const mineSetup = useMyDefaults((s) => s.setup_history);
  const [form, setForm] = useState<ExitDefaults>(mine ?? EXIT_DEFAULTS);
  const [seen, setSeen] = useState(mine);
  if (seen !== mine) {
    setSeen(mine);
    setForm(mine ?? EXIT_DEFAULTS);
  }
  const [targetR, setTargetR] = useState<number | null>(null);
  const run = useSetupRun((s) => s.runs[drawn.id]);
  const minutes = useSetupRun((s) => s.minutes) ?? mineSetup?.minutes ?? SETUP_DEFAULTS.minutes;
  const intraday = isIntraday(interval);
  const history = form.rule === 'mae' ? fromHistory(run, props) : null;
  const wanted = targetR ?? knobs.target_r;
  const live: ExitsQuery | null =
    form.rule === 'manual' || typeof history === 'string'
      ? null
      : {
          symbol,
          interval,
          adjusted,
          time: entry.time,
          entry: entry.price,
          target: target.price,
          stop: stop.price,
          cursor,
          rule: form.rule === 'mae' ? 'price' : form.rule,
          minutes,
          percent: form.percent,
          k: form.k,
          price: history?.stop ?? null,
          targetR: history === null ? wanted : null,
          targetPrice: history?.target ?? null,
          flatBy: intraday ? flatByOf(clock) : null,
          spreadMultiple: knobs.spread_multiple,
        };
  const query = useDebounced(live, 300);
  // The answer is for the inputs of 300 ms ago until the debounce settles: no Apply on it.
  const settled = JSON.stringify(live) === JSON.stringify(query);
  const result = useExits(query);
  const ex = query === null ? undefined : result.data;
  const edit = (change: Partial<ExitDefaults>) => {
    setForm((f) => ({ ...f, ...change }));
  };
  const price = (x: number | null | undefined) => format(x, 'price', { decimals });
  const rOf = (t: number, s: number) => Math.abs(t - entry.price) / Math.abs(entry.price - s);

  return (
    <section className={styles.section} aria-label="Exit rules">
      <h3 className={styles.heading}>Exit rules</h3>
      <div className={styles.settings}>
        <label className={styles.field}>
          Stop rule
          <select
            value={form.rule}
            onChange={(event) => {
              const rule = RULES.find(([k]) => k === event.target.value)?.[0];
              if (rule !== undefined) edit({ rule });
            }}
          >
            {RULES.map(([k, label]) => {
              const range = k === 'range_mid' || k === 'range_edge';
              return (
                <option key={k} value={k} disabled={range && !intraday}>
                  {range && !intraday ? `${label} (intraday bars only)` : label}
                </option>
              );
            })}
          </select>
        </label>
        {form.rule === 'percent' && (
          <NumberField
            label="Stop distance %"
            text="Distance"
            unit="%"
            value={form.percent}
            above={0}
            max={50}
            step={0.25}
            onCommit={(percent) => {
              edit({ percent });
            }}
          />
        )}
        {form.rule === 'atr' && (
          <NumberField
            label="K × ATR(14)"
            text="K"
            value={form.k}
            above={0}
            max={20}
            step={0.5}
            onCommit={(k) => {
              edit({ k });
            }}
          />
        )}
        {form.rule !== 'manual' && form.rule !== 'mae' && (
          <NumberField
            label="Target (R)"
            text="Target"
            unit="R"
            value={wanted}
            above={0}
            max={20}
            step={0.5}
            onCommit={setTargetR}
          />
        )}
        <MyDefaultButtons form="exits" values={form} />
      </div>
      {form.rule === 'manual' ? (
        <p className={styles.summary}>
          The stop and target as drawn. Choose a rule to set them from the session’s bars.
        </p>
      ) : typeof history === 'string' ? (
        <p className={styles.summary} role="status">
          {history}
        </p>
      ) : result.isError ? (
        <p className={styles.empty} role="alert">
          No exits: {result.error.message}
        </p>
      ) : ex === undefined ? (
        <p className={styles.summary}>Reading the session’s bars…</p>
      ) : (
        <>
          <p className={styles.summary}>
            Stop {price(ex.stop)}, target {price(ex.target)} ({r(rOf(ex.target, ex.stop))}).
            {ex.range_high !== null && ex.range_low !== null && (
              <>
                {' '}
                The {format(minutes, 'count')}-minute opening range: {price(ex.range_low)} to{' '}
                {price(ex.range_high)}.
              </>
            )}
            {ex.atr !== null && <> ATR(14): {price(ex.atr)}.</>}
          </p>
          {history !== null && run !== undefined && (
            <p className={styles.summary}>
              From the History tab’s Run ({format(run.levels.firings, 'count')} firings,{' '}
              {format(run.levels.winners, 'count')} winners), in-sample: the stop beyond the
              winners’ MAE at {pct(run.levels.stop_quantile)} ({r(run.levels.stop_r)}), the target
              at every firing’s MFE at {pct(run.levels.target_quantile)} ({r(run.levels.target_r)}
              ).
            </p>
          )}
          <p className={styles.summary}>
            {ex.spread.status === 'checked'
              ? `The spread at that time of day is ${pct(ex.spread.spread)}: a stop at ${price(
                  ex.spread.floor_stop,
                )} or beyond passes (${format(knobs.spread_multiple, 'ratio')}× the spread).`
              : `Spread floor not checked: ${ex.spread.note ?? 'no spread measured'}.`}
            {ex.flat_by_note !== null && ` ${ex.flat_by_note}.`}
          </p>
          {ex.refusals.length > 0 && (
            <ul className={styles.summary} role="alert" aria-label="Why it cannot be applied">
              {ex.refusals.map((x) => (
                <li key={x.code}>
                  {x.reason} {x.fix}
                </li>
              ))}
            </ul>
          )}
          <Button
            variant="primary"
            disabled={ex.refusals.length > 0 || result.isFetching || !settled}
            onClick={() => {
              update(drawn.id, (d) => ({
                ...d,
                points: d.points.map((p, i) =>
                  i === 1 ? { ...p, price: ex.target } : i === 2 ? { ...p, price: ex.stop } : p,
                ),
              }));
            }}
          >
            Apply to the drawing
          </Button>
        </>
      )}
      <p className={styles.note}>
        A plan, not a guarantee: a gap opens past the stop and fills beyond it. Not a prediction.
      </p>
    </section>
  );
}
