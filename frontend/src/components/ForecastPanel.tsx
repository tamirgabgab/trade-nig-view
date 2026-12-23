import { useState } from 'react';

import { transformFor } from '../chart/chartTypes.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useForecastOriginStore } from '../store/forecastOriginStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useStructureStore } from '../store/structureStore.ts';
import { Fold } from './Fold.tsx';
import { ForecastHorizons } from './ForecastHorizons.tsx';
import { ForecastVsActual } from './ForecastVsActual.tsx';
import { LearnLink } from './LearnLink.tsx';
import { forecastOutcomes } from './forecastOutcome.ts';
import styles from './ForecastPanel.module.css';
import { NumberInput } from './NumberInput.tsx';
import { ForecastValidation } from './ForecastValidation.tsx';
import { formatBarTime } from './formatClock.ts';
import { format } from './formatNumber.ts';
import { Skeleton } from './Skeleton.tsx';
import { useChartForecast, usePastOrigin } from './useChartForecast.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { VerdictCard } from './VerdictCard.tsx';
import { forecastVerdict } from './verdicts.ts';
import { Button } from './Button.tsx';
import { symbolName } from './symbolName.ts';

const KS = Array.from({ length: 20 }, (_, i) => i + 1);
const RIDGES = [1, 10, 100, 1000];
const LAGS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];

/**
 * The Forecast tab: the settings of the chart's forecast (k, the model, auto-tuned or manual), the
 * forecast per bar ahead, the walk-forward validation of models A and C against the naive one,
 * and the model's parameters and largest coefficients. While replaying, the forecast stays at its
 * origin until "Forecast from here" moves it to the cursor; a forecast made in the past (replay, or
 * "Forecast from this bar") is compared with the actual bars after it. It opens on the forecast at
 * the last bar ahead (G2); the tables are folded under it.
 */
export function ForecastPanel() {
  const zone = useDisplayTimeZone();
  const on = useStructureStore((s) => s.forecast);
  const toggle = useStructureStore((s) => s.toggleForecast);
  const settings = useStructureStore((s) => s.forecastSettings);
  const set = useStructureStore((s) => s.setForecastSettings);
  const symbol = useChartStore((s) => s.symbol);
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const replaying = useReplayStore((s) => s.mode === 'on' && s.symbol === symbol);
  const from = useReplayStore((s) => s.forecastFrom);
  const cursor = useReplayStore((s) => s.cursor);
  const fromHere = useReplayStore((s) => s.forecastFromHere);
  const pastOrigin = usePastOrigin();
  const setOrigin = useForecastOriginStore((s) => s.setOrigin);
  // Heikin Ashi and other transformed bars are not the real closes: nothing to compare with.
  const realBars = useChartStore((s) => transformFor(s.chartType) === 'none');
  const bars = useChartDataStore((s) => (realBars ? s.data?.bars : undefined));
  const forecast = useChartForecast(true);
  // The window being typed: applied on Enter or when the field is left, not on every keystroke.
  const [windowDraft, setWindowDraft] = useState<string | null>(null);
  const commitWindow = () => {
    if (windowDraft !== null && windowDraft.trim() !== '' && Number.isFinite(Number(windowDraft))) {
      set({ window: Number(windowDraft) });
    }
    setWindowDraft(null);
  };
  const f = forecast.data;
  const verdict = f === undefined ? null : forecastVerdict(f, decimals);
  const outcomes = f === undefined || bars === undefined ? [] : forecastOutcomes(f, bars);

  // A forecast from a past bar (asked for, or a replay) shows what happened above the details.
  const comparing = outcomes.length > 0 && bars !== undefined;
  const versus = f !== undefined && (
    <section className={styles.section} aria-label="Forecast vs actual">
      <h3 className={styles.heading}>
        Forecast vs actual{' '}
        <span className={styles.how}>
          <LearnLink target="forecasting#one-forecast-against-what-happened">
            How to read it
          </LearnLink>
        </span>
      </h3>
      {comparing ? (
        <ForecastVsActual
          forecast={f}
          bars={bars}
          outcomes={outcomes}
          decimals={decimals}
          zone={zone}
        />
      ) : (
        <p className={styles.note}>
          {!realBars
            ? 'Switch to candles or bars: this chart type does not show the real closes.'
            : replaying
              ? 'Step forward (Shift+→ or Play) to reveal the actual bars against the forecast.'
              : 'Right-click a past bar on the chart and pick "Forecast from this bar" to see a forecast against what happened next, or replay.'}
        </p>
      )}
    </section>
  );

  return (
    <div className={styles.panel}>
      <div className={styles.settings}>
        <label className={styles.check}>
          <input type="checkbox" checked={on} onChange={toggle} />
          Show on chart
        </label>
        <label className={styles.field}>
          Bars ahead
          <select
            value={settings.k}
            onChange={(event) => {
              set({ k: Number(event.target.value) });
            }}
          >
            {KS.map((k) => (
              <option key={k} value={k}>
                {k}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Model
          <select
            value={settings.model}
            onChange={(event) => {
              set({ model: event.target.value === 'a' ? 'a' : 'c' });
            }}
          >
            <option value="c">C: Ridge + HAR</option>
            <option value="a">A: OLS</option>
          </select>
        </label>
        <label className={styles.check}>
          <input
            type="checkbox"
            checked={settings.auto}
            onChange={(event) => {
              set({ auto: event.target.checked });
            }}
          />
          Auto-tune
        </label>
        {!settings.auto && (
          <>
            <label className={styles.field}>
              Window
              <NumberInput
                min={0}
                step={50}
                value={windowDraft ?? settings.window}
                title="Training bars (0 = all the history, else at least 60)"
                onChange={(event) => {
                  setWindowDraft(event.target.value);
                }}
                onBlur={commitWindow}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') commitWindow();
                }}
              />
            </label>
            {settings.model === 'c' && (
              <label className={styles.field}>
                Ridge
                <select
                  value={settings.ridge}
                  onChange={(event) => {
                    set({ ridge: Number(event.target.value) });
                  }}
                >
                  {RIDGES.map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label className={styles.field}>
              Past bars
              <select
                value={settings.lags}
                onChange={(event) => {
                  set({ lags: Number(event.target.value) });
                }}
              >
                {LAGS.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </label>
          </>
        )}
      </div>
      {replaying && (
        <div className={styles.settings}>
          <span className={styles.summary}>
            Frozen at {from === null ? '—' : formatBarTime(from, zone)}
          </span>
          <Button size="sm" disabled={cursor === null || cursor === from} onClick={fromHere}>
            Forecast from here
          </Button>
        </div>
      )}
      {pastOrigin !== null && (
        <div className={styles.settings}>
          <span className={styles.summary}>From a past bar: {formatBarTime(pastOrigin, zone)}</span>
          <Button
            size="sm"
            onClick={() => {
              setOrigin(null);
            }}
          >
            Back to the last bar
          </Button>
        </div>
      )}
      {forecast.isError ? (
        <p className={styles.empty} role="alert">
          No forecast: {forecast.error.message}
        </p>
      ) : f === undefined ? (
        <Skeleton label="Computing the forecast (tuning takes a second or two)…" />
      ) : (
        <>
          {verdict !== null && (
            <VerdictCard
              title={`${symbolName(f.symbol)} from ${formatBarTime(f.lastTime, zone)}`}
              verdict={verdict}
            />
          )}
          {comparing && versus}
          <Fold id="forecast">
            <section className={styles.section} aria-label="Forecast">
              <h3 className={styles.heading}>
                {symbolName(f.symbol)} from {formatBarTime(f.lastTime, zone)}
              </h3>
              <ForecastHorizons forecast={f} decimals={decimals} />
            </section>
            {!comparing && versus}
            <section className={styles.section} aria-label="Validation">
              <h3 className={styles.heading}>
                Validation out of sample{' '}
                <span className={styles.how}>
                  <LearnLink target="forecasting#is-it-any-good-the-validation">
                    How it is measured
                  </LearnLink>
                </span>
              </h3>
              <ForecastValidation forecast={f} />
            </section>
            <section className={styles.section} aria-label="Model">
              <h3 className={styles.heading}>Model</h3>
              <p className={styles.summary}>
                {f.auto ? 'Tuned' : 'Manual'}: window {f.params.window ?? 'all'}
                {f.model === 'c' && `, ridge ${String(f.params.ridge)}`}, past bars {f.params.lags}
              </p>
              <table className={styles.table} aria-label="Largest coefficients">
                <thead>
                  <tr>
                    <th scope="col">Feature (next return)</th>
                    <th scope="col">Coefficient</th>
                  </tr>
                </thead>
                <tbody>
                  {[...f.coefficients]
                    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
                    .slice(0, 6)
                    .map((c) => (
                      <tr key={c.feature}>
                        <th scope="row">{c.feature}</th>
                        <td>{format(c.value, 'ratio')}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </section>
          </Fold>
          <p className={`${styles.note} ${styles.section}`}>
            Probabilities from past bars only, checked out of sample in the details. A research
            tool, not investment advice.
          </p>
        </>
      )}
    </div>
  );
}
