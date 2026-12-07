import { useMutation } from '@tanstack/react-query';
import { Percent } from 'lucide-react';
import { useState } from 'react';

import { usePortfolioModels } from '../api/accounts.ts';
import { isIntraday } from '../api/bars.ts';
import { runOdds, type Odds, type OddsRange, type OddsRequest } from '../api/odds.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { Button } from './Button.tsx';
import { EmptyState } from './EmptyState.tsx';
import { flatByOf } from './exitRulesView.ts';
import styles from './ForecastPanel.module.css';
import { format, formatPrice } from './formatNumber.ts';
import { pct2 as pct } from './formatStats.ts';
import { LearnLink } from './LearnLink.tsx';
import { oddsVerdict } from './oddsView.ts';
import { ReliabilityChart } from './ReliabilityChart.tsx';
import { SETUPS } from './setupHistoryView.ts';
import { Skeleton } from './Skeleton.tsx';
import { useDrawnPlan } from './useDrawnPlan.ts';
import { VerdictCard } from './VerdictCard.tsx';

const STATUS: Record<Odds['sources'][number]['status'], string> = {
  kept: 'Kept',
  zero: 'Weight 0: adds nothing',
  left_out: 'Left out',
};
const CENTRES: Record<OddsRange['centre'], string> = {
  forecast: 'Forecast (F1)',
  zero: 'Zero',
};
const METHODS: Record<OddsRange['method'], string> = {
  split: 'Split',
  normalised: 'Normalised by volatility',
};

const stat = (x: number | null) => format(x, 'stat');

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
  const clock = useSettingsStore((s) => s.sessionClock);
  const setup = useSetupRun((s) => s.setup);
  const models = usePortfolioModels();
  const { drawn, entry, target, stop, h, cursor } = useDrawnPlan();
  const [model, setModel] = useState('');
  const run = useMutation({ mutationFn: runOdds });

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
  };
  const stale =
    run.variables !== undefined && JSON.stringify(run.variables) !== JSON.stringify(request);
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
            if (drawn !== undefined) run.mutate(request);
          }}
        >
          Run
        </Button>
      </div>
      <p className={`${styles.note} ${styles.section}`}>
        The setup input is the History tab’s form:{' '}
        {setupName === undefined ? 'none yet (open the History tab)' : setupName}.
      </p>
      {run.isError ? (
        <p className={styles.empty} role="alert">
          No odds: {run.error.message}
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
        <Result odds={run.data} stale={stale} />
      )}
    </div>
  );
}

function Result({ odds, stale }: { odds: Odds; stale: boolean }) {
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const reliability = {
    n: odds.scored,
    brier: odds.brier ?? Number.NaN,
    brierBase: odds.brier_constant ?? Number.NaN,
    forecast: odds.reliability.map((b) => b.forecast),
    observed: odds.reliability.map((b) => b.observed),
    count: odds.reliability.map((b) => b.count),
  };
  return (
    <>
      {stale && (
        <p className={`${styles.note} ${styles.section}`} role="status">
          The drawing or the fields changed since this Run: Run again to see them.
        </p>
      )}
      <VerdictCard title="Odds" verdict={oddsVerdict(odds)} />
      <section className={styles.section} aria-label="Out of sample">
        <h3 className={styles.heading}>
          Out of sample: Brier, lower is better ({format(odds.scored, 'count')} bars scored)
        </h3>
        <table className={styles.table} aria-label="Odds Brier scores">
          <thead>
            <tr>
              <th scope="col">Model</th>
              <th scope="col">Brier</th>
              <th scope="col">Bars</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Combined</th>
              <td data-digits>{stat(odds.brier)}</td>
              <td>{format(odds.scored, 'count')}</td>
            </tr>
            {odds.sources.map((s) => (
              <tr key={s.id}>
                <th scope="row">{s.name} alone</th>
                <td data-digits>{stat(s.brier)}</td>
                <td>{format(s.n, 'count')}</td>
              </tr>
            ))}
            <tr>
              <th scope="row">Constant (the base rate)</th>
              <td data-digits>{stat(odds.brier_constant)}</td>
              <td>{format(odds.scored, 'count')}</td>
            </tr>
          </tbody>
        </table>
        {odds.scored > 0 && (
          <div className={styles.calibration}>
            <ReliabilityChart calibration={reliability} />
          </div>
        )}
      </section>
      <section className={styles.section} aria-label="Sources">
        <h3 className={styles.heading}>The sources now</h3>
        <table className={styles.table} aria-label="Odds sources">
          <thead>
            <tr>
              <th scope="col">Source</th>
              <th scope="col">Now</th>
              <th scope="col">Weights</th>
              <th scope="col">Kept in refits</th>
            </tr>
          </thead>
          <tbody>
            {odds.sources.map((s) => (
              <tr key={s.id}>
                <th scope="row">{s.name}</th>
                <td>
                  {STATUS[s.status]}
                  {s.why !== null && `: ${s.why}`}
                </td>
                <td>
                  {s.weights.length === 0
                    ? '—'
                    : s.weights.map((w) => format(w, 'ratio')).join(', ')}
                </td>
                <td>{pct(s.kept_share)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section className={styles.section} aria-label="Ranges">
        <h3 className={styles.heading}>
          The move over {format(odds.h, 'count')} bars: conformal ranges
        </h3>
        <table className={styles.table} aria-label="Odds ranges">
          <thead>
            <tr>
              <th scope="col">Centre</th>
              <th scope="col">Method</th>
              <th scope="col">Stated</th>
              <th scope="col">Measured</th>
              <th scope="col">Range now</th>
              <th scope="col">Prices</th>
            </tr>
          </thead>
          <tbody>
            {odds.ranges.map((r) => (
              <tr key={`${r.centre}-${r.method}-${String(r.coverage)}`}>
                <th scope="row">{CENTRES[r.centre]}</th>
                <td>{METHODS[r.method]}</td>
                <td>{pct(r.coverage)}</td>
                <td>
                  {r.measured === null
                    ? 'not tested yet'
                    : `${pct(r.measured)} of ${format(r.tested, 'count')}`}
                </td>
                {r.low === null || r.high === null ? (
                  <td colSpan={2}>{r.why}</td>
                ) : (
                  <>
                    <td>
                      {format(r.low_pct, 'percent')} to {format(r.high_pct, 'percent')}
                    </td>
                    <td>
                      {formatPrice(r.low, decimals)} to {formatPrice(r.high, decimals)}
                    </td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <p className={`${styles.note} ${styles.section}`}>
        {format(odds.labelled, 'count')} bars labelled, {format(odds.neither, 'count')} hit neither
        level and are left out; {format(odds.fitted, 'count')} of {format(odds.refits, 'count')}{' '}
        refits had enough events. A range holds its coverage on average when the past moves are
        exchangeable with the next one, not on every day (
        <LearnLink target="odds">how it is measured</LearnLink>). A probability is information, not
        a recommendation.
      </p>
    </>
  );
}
