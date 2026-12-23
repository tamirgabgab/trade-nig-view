import { TAB_ESTIMATORS, useVolatility, type VolatilityQuery } from '../api/volatility.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import {
  FACTORS,
  SQUEEZE_HORIZONS,
  THRESHOLDS,
  useVolatilityStore,
} from '../store/volatilityStore.ts';
import { Fold } from './Fold.tsx';
import { formatBarTime } from './formatClock.ts';
import styles from './ForecastPanel.module.css';
import { LearnLink } from './LearnLink.tsx';
import { RankGauge } from './RankGauge.tsx';
import { Skeleton } from './Skeleton.tsx';
import { symbolName } from './symbolName.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { VerdictCard } from './VerdictCard.tsx';
import { volatilityVerdict } from './verdicts.ts';
import { VolatilityDetails } from './VolatilityDetails.tsx';
import { HORIZON_LABELS } from './volatilityFormat.ts';

/**
 * The Volatility tab (P3 V1): the volatility cone of the chart's symbol, from the bars up to the
 * last one or, while replaying, up to the cursor; its estimator, units and squeeze definition. It
 * opens on today's volatility and its rank (G2), the cone folded under it.
 */
export function VolatilityPanel() {
  const zone = useDisplayTimeZone();
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const adjusted = useChartStore((s) => s.adjusted);
  const prefs = useVolatilityStore((s) => s.prefs);
  const set = useVolatilityStore((s) => s.setPrefs);
  const replaying = useReplayStore((s) => s.mode === 'on' && s.symbol === symbol);
  const cursor = useReplayStore((s) => s.cursor);
  const query: VolatilityQuery = {
    symbol,
    interval,
    adjusted,
    estimator: prefs.estimator,
    horizon: prefs.horizon,
    threshold: prefs.threshold,
    factor: prefs.factor,
    origin: replaying && cursor !== null ? barSeconds(cursor) : null,
  };
  const result = useVolatility(query);
  const v = result.data;
  const headline = v === undefined ? null : volatilityVerdict(v, prefs.annual);

  return (
    <div className={styles.panel}>
      <div className={styles.settings}>
        <label className={styles.field}>
          Estimator
          <select
            value={prefs.estimator}
            onChange={(event) => {
              set({ estimator: event.target.value as (typeof TAB_ESTIMATORS)[number]['id'] });
            }}
          >
            {TAB_ESTIMATORS.map((e) => (
              <option key={e.id} value={e.id}>
                {e.label}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Units
          <select
            value={prefs.annual ? 'year' : 'bar'}
            onChange={(event) => {
              set({ annual: event.target.value === 'year' });
            }}
          >
            <option value="year">% a year</option>
            <option value="bar">% a bar</option>
          </select>
        </label>
        <label className={styles.field}>
          Squeeze over
          <select
            value={prefs.horizon}
            onChange={(event) => {
              set({ horizon: event.target.value as (typeof SQUEEZE_HORIZONS)[number] });
            }}
          >
            {SQUEEZE_HORIZONS.map((h) => (
              <option key={h} value={h}>
                {HORIZON_LABELS[h]}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Rank ≤
          <select
            value={prefs.threshold}
            onChange={(event) => {
              set({ threshold: Number(event.target.value) });
            }}
          >
            {THRESHOLDS.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Expansion ×
          <select
            value={prefs.factor}
            onChange={(event) => {
              set({ factor: Number(event.target.value) });
            }}
          >
            {FACTORS.map((f) => (
              <option key={f} value={f}>
                {f}
              </option>
            ))}
          </select>
        </label>
      </div>
      {result.isError ? (
        <p className={styles.empty} role="alert">
          No volatility cone: {result.error.message}
        </p>
      ) : v === undefined ? (
        <Skeleton label="Measuring the volatility…" />
      ) : (
        <>
          {headline === null ? (
            <h3 className={`${styles.heading} ${styles.section}`}>
              {symbolName(v.symbol)} at {formatBarTime(v.lastTime, zone)}
            </h3>
          ) : (
            <VerdictCard
              title={`${symbolName(v.symbol)} at ${formatBarTime(v.lastTime, zone)}`}
              verdict={headline.verdict}
            >
              {headline.gauge !== null && <RankGauge gauge={headline.gauge} />}
            </VerdictCard>
          )}
          <Fold id="volatility">
            <VolatilityDetails v={v} annual={prefs.annual} />
          </Fold>
          <p className={`${styles.note} ${styles.section}`}>
            From past bars only (
            {v.estimator === 'realized_5m' ? (
              <LearnLink target="realized-volatility">
                how it is measured from the 5m bars
              </LearnLink>
            ) : (
              <LearnLink target="historical-volatility">how it is measured</LearnLink>
            )}
            ).{' '}
            {v.estimator === 'realized_5m' &&
              'At the last complete session: a session still trading has no realized variance yet. '}
            A research tool, not investment advice.
          </p>
        </>
      )}
    </div>
  );
}
