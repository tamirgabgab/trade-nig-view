import { Percent } from 'lucide-react';
import { useState } from 'react';

import { usePortfolioModels } from '../api/accounts.ts';
import { isIntraday } from '../api/bars.ts';
import { runOdds, type OddsRequest } from '../api/odds.ts';
import { useSharedRun } from '../api/useSharedRun.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { Button } from './Button.tsx';
import { EmptyState } from './EmptyState.tsx';
import { flatByOf } from './exitRulesView.ts';
import { format } from './formatNumber.ts';
import styles from './ForecastPanel.module.css';
import { SETUPS } from './setupHistoryView.ts';
import { OddsResult } from './OddsResult.tsx';
import { Skeleton } from './Skeleton.tsx';
import { useDrawnPlan } from './useDrawnPlan.ts';

/**
 * The Trade plan's Odds tab (DT11, ADR 0130): one calibrated P(target before stop) for the
 * drawing, stacked from the forecast (F1), a saved model's meta-label (AG6), the regime (G1), the
 * History form's setup (DT1) and the session's clock (DT2), walked forward and judged out of
 * sample against the constant; and the move's conformal ranges over the drawing's horizon, with
 * their measured coverage beside the stated one.
 */
export function OddsPanel() {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const adjusted = useChartStore((s) => s.adjusted);
  const knobs = useSettingsStore((s) => s.probabilities);
  const whatIf = useSettingsStore((s) => s.why);
  const quant = useSettingsStore((s) => s.quant);
  const clock = useSettingsStore((s) => s.sessionClock);
  const form = useSetupRun((s) => s.setup);
  // A strategy setup with no strategy picked yet (as History's disabled Run): no setup source.
  const setup = form?.kind === 'strategy' && form.strategy === null ? null : form;
  const models = usePortfolioModels();
  const { drawn, entry, target, stop, h, cursor } = useDrawnPlan();
  const [model, setModel] = useState('');
  const lastBar = useChartDataStore((s) => s.data?.bars.at(-1)?.time);
  const run = useSharedRun(
    'odds',
    ({ request }: { id: string; bar: string | number | undefined; request: OddsRequest }) =>
      runOdds(request),
    // The journal (DT13) freezes this Run with a decision on the same drawing and bar.
    (o, { id, bar, request: sent }) => {
      useSetupRun.getState().setOdds(id, {
        symbol: sent.symbol,
        interval: sent.interval,
        entry: sent.entry,
        stop: sent.stop,
        target: sent.target,
        h: sent.h,
        bar,
        closesAt: o.origin_closes_at,
        nextClosesAt: o.next_closes_at,
        odds: {
          p: o.p,
          why: o.why,
          origin_time: o.origin_time,
          beats_constant: o.beats_constant,
          brier: o.brier,
          brier_constant: o.brier_constant,
        },
      });
    },
  );

  if (entry === undefined || target === undefined || stop === undefined) {
    return (
      <EmptyState
        icon={<Percent size={20} />}
        action={{
          label: 'Pick the Trade plan tool',
          onClick: () => {
            useDrawingStore.getState().setTool('trade_plan', 'measure-tools');
          },
        }}
      >
        Draw a Trade plan first: the probability is of its target before its stop, within its
        holding time.
      </EmptyState>
    );
  }
  const names = [...new Set(models.map((m) => m.name))];
  const request: OddsRequest = {
    symbol,
    interval,
    adjusted,
    time: entry.time,
    entry: entry.price,
    target: target.price,
    stop: stop.price,
    h,
    cursor,
    flat_by: isIntraday(interval) ? flatByOf(clock) : null,
    setup,
    meta_model: names.includes(model) ? model : null,
    settings: knobs,
    what_if: whatIf,
    quant,
  };
  const ran = run.variables?.request;
  const stale = ran !== undefined && JSON.stringify(ran) !== JSON.stringify(request);
  const setupName = SETUPS.find(([k]) => k === setup?.kind)?.[1];

  return (
    <div className={styles.panel}>
      <div className={styles.settings}>
        <label className={styles.field}>
          Meta-label model
          <select
            value={names.includes(model) ? model : ''}
            onChange={(event) => {
              setModel(event.target.value);
            }}
          >
            <option value="">None</option>
            {names.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <Button
          variant="primary"
          disabled={run.isPending}
          onClick={() => {
            if (drawn !== undefined) run.mutate({ id: drawn.id, bar: lastBar, request });
          }}
        >
          Run
        </Button>
      </div>
      <p className={`${styles.note} ${styles.section}`}>
        The setup input is the History tab’s form:{' '}
        {setupName === undefined ? 'none (no strategy picked)' : setupName}.
      </p>
      {/* A failed Run's error is of its own request; another drawing shows the empty state. */}
      {run.isError && !stale ? (
        <p className={styles.empty} role="alert">
          No odds: {run.error?.message}
        </p>
      ) : run.isPending ? (
        <Skeleton label="Walking the model forward…" />
      ) : run.data === undefined ? (
        <p className={`${styles.summary} ${styles.section}`}>
          Run: every past bar is labelled by whether this drawing’s target or stop came first within{' '}
          {format(h, 'count')} bars; the sources are stacked, walked forward and calibrated on
          earlier windows only.
        </p>
      ) : (
        <OddsResult odds={run.data} stale={stale} />
      )}
    </div>
  );
}
