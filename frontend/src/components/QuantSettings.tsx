import { ESTIMATORS, MEANS, QUANT_RANGES } from '../store/quantSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { LearnLink } from './LearnLink.tsx';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

type Numeric = keyof typeof QUANT_RANGES;

const FIELDS: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'window', label: 'Regression window', unit: 'days', step: 1 },
  { key: 'min_half_life', label: 'Shortest half-life', unit: 'days', step: 1 },
  { key: 'max_half_life', label: 'Longest half-life', unit: 'days', step: 1 },
  { key: 'entry', label: 'Candidate beyond |s|', step: 0.05 },
];

const PORTFOLIO: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'cov_window', label: 'Covariance window', unit: 'days', step: 1 },
  { key: 'ewma_lambda', label: 'EWMA decay λ', step: 0.01 },
  { key: 'risk_aversion', label: 'Risk aversion λ', step: 0.5 },
];

/** The windows are counts of days: a typed 100.5 is kept as 101 (the backend takes integers). */
const whole = (key: Numeric, v: number) =>
  key === 'window' || key === 'cov_window' ? Math.round(v) : v;

const names = <T extends string>(all: readonly (readonly [T, string])[]) =>
  Object.fromEntries(all) as Record<T, string>;

/**
 * Settings › Quant (QB1, ADR 0142): the residual's regression window and half-life band (the
 * Sectors view's Residuals tab and the Odds tab's s-score source), and the s-score levels the
 * tab marks. A change that would reverse the band is not kept. QB2a (ADR 0143): the Portfolio
 * tab's covariance window and estimator, EWMA's decay, the risk aversion and the mean.
 */
export function QuantSettings() {
  const q = useSettingsStore((s) => s.quant);
  const set = useSettingsStore((s) => s.set);

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Residual s-score</legend>
        <div className={styles.fields}>
          {FIELDS.map((f) => (
            <NumberField
              key={f.key}
              label={f.label}
              unit={f.unit}
              value={q[f.key]}
              {...(f.key === 'entry'
                ? { above: QUANT_RANGES.entry[0] }
                : { min: QUANT_RANGES[f.key][0] })}
              max={QUANT_RANGES[f.key][1]}
              step={f.step}
              onCommit={(v) => {
                const next = { ...q, [f.key]: whole(f.key, v) };
                if (next.min_half_life <= next.max_half_life) {
                  set({ quant: next });
                }
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          Each stock&apos;s daily returns are regressed on SPY and its sector ETF over the window;
          the s-score is shown only when the residual&apos;s half-life is inside the band.{' '}
          <LearnLink target="residual-mean-reversion">How it works</LearnLink>
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Portfolio</legend>
        <div className={styles.fields}>
          <SettingChoice
            id="settings-cov-estimator"
            label="Covariance"
            value={q.cov_estimator}
            all={ESTIMATORS.map(([id]) => id)}
            names={names(ESTIMATORS)}
            long
            onChange={(cov_estimator) => {
              set({ quant: { ...q, cov_estimator } });
            }}
          />
          <SettingChoice
            id="settings-mean"
            label="Expected return"
            value={q.mean}
            all={MEANS.map(([id]) => id)}
            names={names(MEANS)}
            onChange={(mean) => {
              set({ quant: { ...q, mean } });
            }}
          />
          {PORTFOLIO.map((f) => (
            <NumberField
              key={f.key}
              label={f.label}
              unit={f.unit}
              value={q[f.key]}
              min={QUANT_RANGES[f.key][0]}
              max={QUANT_RANGES[f.key][1]}
              step={f.step}
              onCommit={(v) => {
                set({ quant: { ...q, [f.key]: whole(f.key, v) } });
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          The Sectors view&apos;s Portfolio tab: daily returns over the window, the covariance
          shrunk toward constant correlation (Ledoit-Wolf), weighted toward the last days (EWMA, its
          λ), or each symbol&apos;s Yang-Zhang volatility over the shrunk correlation. The optimum
          maximises the mean less λ/2 times the variance; Bayes-Stein pulls each mean toward the
          minimum variance portfolio&apos;s.{' '}
          <LearnLink target="portfolio-optimization">How it works</LearnLink>
        </p>
      </fieldset>
    </>
  );
}
