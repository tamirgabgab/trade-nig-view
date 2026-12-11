import { ABOVE, ESTIMATORS, MEANS, QUANT_RANGES } from '../store/quantSettings.ts';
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

const LIMITS: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'cap', label: 'Most in one symbol', unit: 'of the book', step: 0.05 },
  { key: 'l1_limit', label: 'Gross limit (L1)', unit: '× the book', step: 0.1 },
  { key: 'l2', label: 'L2 penalty η', unit: 'variances', step: 0.5 },
  { key: 'turnover_cost', label: 'Turnover cost τ', unit: 'variances', step: 0.1 },
];

/** A number field of the Quant settings, its least excluded where `ABOVE` says. */
function bounds(key: Numeric) {
  const [lo, hi] = QUANT_RANGES[key];
  return { ...(ABOVE.has(key) ? { above: lo } : { min: lo }), max: hi };
}

/** The windows are counts of days: a typed 100.5 is kept as 101 (the backend takes integers). */
const whole = (key: Numeric, v: number) =>
  key === 'window' || key === 'cov_window' ? Math.round(v) : v;

const names = <T extends string>(all: readonly (readonly [T, string])[]) =>
  Object.fromEntries(all) as Record<T, string>;

/**
 * Settings › Quant (QB1, ADR 0142): the residual's regression window and half-life band (the
 * Sectors view's Residuals tab and the Odds tab's s-score source), and the s-score levels the
 * tab marks. A change that would reverse the band is not kept. QB2a (ADR 0143): the Portfolio
 * tab's covariance window and estimator, EWMA's decay, the risk aversion and the mean. QB2b
 * (ADR 0145): the constrained portfolios' limits (the Portfolio tab and the ETF lab).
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
              {...bounds(f.key)}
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
      <fieldset className={styles.group}>
        <legend className={panel.label}>Constraints</legend>
        <div className={styles.fields}>
          {LIMITS.map((f) => (
            <NumberField
              key={f.key}
              label={f.label}
              unit={f.unit}
              value={q[f.key]}
              {...bounds(f.key)}
              step={f.step}
              onCommit={(v) => {
                set({ quant: { ...q, [f.key]: v } });
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          The Portfolio tab&apos;s and the ETF lab&apos;s constrained portfolios: long-only with
          each weight at most the cap (raised to 1/N); the sum of the weights&apos; sizes at most
          the L1 limit (1 is long-only, 1.6 a 130/30 book); the covariance plus η average variances
          on its diagonal (0 is minimum variance, a large η 1/N); and τ average variances times the
          weights traded. The agents&apos; capped weighting keeps its own cap of 25%.{' '}
          <LearnLink target="constrained-portfolios">How it works</LearnLink>
        </p>
      </fieldset>
    </>
  );
}
