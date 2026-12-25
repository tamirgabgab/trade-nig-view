import {
  ANNUALISATIONS,
  CALC_RANGES,
  DRAWS_CHOICES,
  MAX_VAR_LEVELS,
  SIGMAS,
  VAR_LEVEL_CHOICES,
  type Calculations,
} from '../store/calcSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

const ANNUALISATION_NAMES: Record<Calculations['annualisation'], string> = {
  measured: 'Measured from the bars (365.25 days)',
  calendar_365: '365 days',
  trading_252: '252 trading days',
};
const SIGMA_NAMES: Record<Calculations['sigma'], string> = {
  sample: 'Sample (n − 1)',
  population: 'Population (n)',
};
const DRAWS = DRAWS_CHOICES.map(String);
const DRAWS_NAMES = Object.fromEntries(DRAWS_CHOICES.map((d) => [String(d), format(d, 'count')]));

/**
 * Settings › Calculations (DEF6, ADR 0131): how a run's metrics are annualised and measured, the
 * Risk card's VaR levels, the luck check's resamples, and the share held out. A change applies to
 * the runs asked after it; a run on screen keeps the values it was computed with.
 */
export function CalculationsSettings() {
  const c = useSettingsStore((s) => s.calculations);
  const setAll = useSettingsStore((s) => s.set);
  const set = (patch: Partial<Calculations>) => {
    setAll({ calculations: { ...c, ...patch } });
  };
  const levels = new Set(c.var_levels);

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Metrics of a run</legend>
        <SettingChoice
          id="calc-annualisation"
          long
          label="Annualisation"
          value={c.annualisation}
          all={ANNUALISATIONS}
          names={ANNUALISATION_NAMES}
          onChange={(annualisation) => {
            set({ annualisation });
          }}
        />
        <div className={styles.fields}>
          <NumberField
            label="Risk-free rate, a year (%)"
            text="Risk-free rate, a year"
            unit="%"
            value={c.risk_free_pct}
            min={CALC_RANGES.risk_free_pct[0]}
            max={CALC_RANGES.risk_free_pct[1]}
            step={0.25}
            onCommit={(risk_free_pct) => {
              set({ risk_free_pct });
            }}
          />
        </div>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={c.cash_interest}
            onChange={(event) => {
              set({ cash_interest: event.target.checked });
            }}
          />
          Idle cash earns this rate
        </label>
        <SettingChoice
          id="calc-sigma"
          long
          label="Standard deviation"
          value={c.sigma}
          all={SIGMAS}
          names={SIGMA_NAMES}
          onChange={(sigma) => {
            set({ sigma });
          }}
        />
        <p className={styles.hint}>
          The volatility, the Sharpe and the Sortino of a backtest, research and the evaluations.
          The interest on idle cash also applies to a new leaderboard run, paper account and paper
          agent; a rule&apos;s entries and exits never move.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>VaR levels</legend>
        <ul className={styles.providers}>
          {VAR_LEVEL_CHOICES.map((l) => {
            const on = levels.has(l);
            return (
              <li key={l}>
                <label className={panel.check}>
                  <input
                    type="checkbox"
                    checked={on}
                    // One level at least, three at most.
                    disabled={on ? levels.size === 1 : levels.size >= MAX_VAR_LEVELS}
                    onChange={(event) => {
                      const next = event.target.checked
                        ? [...c.var_levels, l]
                        : c.var_levels.filter((x) => x !== l);
                      set({ var_levels: next.sort((a, b) => a - b) });
                    }}
                  />
                  {format(l, 'fraction')}
                </label>
              </li>
            );
          })}
        </ul>
        <p className={styles.hint}>Up to three, offered by the Risk tab.</p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Resampling and holdout</legend>
        <SettingChoice
          id="calc-draws"
          label="Luck check draws"
          value={String(c.draws)}
          all={DRAWS}
          names={DRAWS_NAMES}
          onChange={(d) => {
            set({ draws: Number(d) });
          }}
        />
        <div className={styles.fields}>
          <NumberField
            label="Seed"
            kind="count"
            value={c.seed}
            min={CALC_RANGES.seed[0]}
            max={CALC_RANGES.seed[1]}
            step={1}
            onCommit={(v) => {
              set({ seed: Math.round(v) });
            }}
          />
          <NumberField
            label="Held out (%)"
            text="Held out"
            unit="%"
            value={c.holdout_pct}
            min={CALC_RANGES.holdout_pct[0]}
            max={CALC_RANGES.holdout_pct[1]}
            step={5}
            onCommit={(v) => {
              set({ holdout_pct: Math.round(v) });
            }}
          />
          <NumberField
            label="Trades a leaderboard row needs"
            kind="count"
            value={c.min_trades}
            min={CALC_RANGES.min_trades[0]}
            max={CALC_RANGES.min_trades[1]}
            step={1}
            onCommit={(v) => {
              set({ min_trades: Math.round(v) });
            }}
          />
          <NumberField
            label="Cuts risk: fall against holding's (%)"
            text="Cuts risk: fall against holding's"
            unit="%"
            value={c.risk_fall_pct}
            min={CALC_RANGES.risk_fall_pct[0]}
            max={CALC_RANGES.risk_fall_pct[1]}
            step={5}
            onCommit={(v) => {
              set({ risk_fall_pct: Math.round(v) });
            }}
          />
          <NumberField
            label="Robustness check: Sharpe left (%)"
            text="Robustness check: Sharpe left"
            unit="%"
            value={c.passport_keep_pct}
            min={CALC_RANGES.passport_keep_pct[0]}
            max={CALC_RANGES.passport_keep_pct[1]}
            step={5}
            onCommit={(v) => {
              set({ passport_keep_pct: Math.round(v) });
            }}
          />
        </div>
        <p className={styles.hint}>
          The held-out share is the last part of the history that Ideas and a new leaderboard run
          never fit on; each run records the values it used. A model passes as &quot;Cuts risk&quot;
          when its account falls at most this share of holding&apos;s deepest fall, with a better
          Sharpe. The robustness check is a test of its own, before an account: what it changes must
          leave at least the last share of the model&apos;s Sharpe.
        </p>
      </fieldset>
    </>
  );
}
