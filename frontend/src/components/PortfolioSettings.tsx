import {
  ABOVE,
  PORTFOLIO_RANGES,
  TAX_BASES,
  type PortfolioSettings as Knobs,
} from '../store/portfolioSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

type Numeric = keyof typeof PORTFOLIO_RANGES;

const PLAN: { key: Numeric; label: string; unit: string; step: number }[] = [
  { key: 'min_trade_ils', label: 'Smallest trade', unit: '₪', step: 100 },
  { key: 'max_fee_pct', label: 'Largest fee', unit: '% of the trade', step: 0.1 },
];

const WARNINGS: { key: Numeric; label: string; unit: string; step: number }[] = [
  { key: 'warn_holding_pct', label: 'One holding above', unit: '%', step: 1 },
  { key: 'warn_currency_pct', label: 'One currency above', unit: '%', step: 1 },
  { key: 'warn_sector_pct', label: 'One sector above', unit: '%', step: 1 },
  { key: 'warn_var_share_pct', label: "One holding's share of the VaR above", unit: '%', step: 1 },
  { key: 'warn_top5_pct', label: 'The five largest together above', unit: '%', step: 1 },
];

function bounds(key: Numeric) {
  const [lo, hi] = PORTFOLIO_RANGES[key];
  return { ...(ABOVE.has(key) ? { above: lo } : { min: lo }), max: hi };
}

/**
 * Settings › Portfolio (XY14 and XY15, ADR 0194): the rebalancing plan's smallest trade and
 * largest fee share, how a sale's gain is taxed (by the law or nominal), the VaR's level, and the
 * Risk tab's warnings. An account's fee and tax exemption are its own (Fees & tax on the page).
 */
export function PortfolioSettings() {
  const p = useSettingsStore((s) => s.portfolio);
  const set = useSettingsStore((s) => s.set);
  const field = (f: { key: Numeric; label: string; unit: string; step: number }) => (
    <NumberField
      key={f.key}
      label={f.label}
      unit={f.unit}
      value={p[f.key]}
      {...bounds(f.key)}
      step={f.step}
      onCommit={(v) => {
        set({ portfolio: { ...p, [f.key]: v } satisfies Knobs });
      }}
    />
  );
  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Rebalancing plan</legend>
        <div className={styles.fields}>
          {PLAN.map(field)}
          <SettingChoice
            id="settings-tax-base"
            label="Capital gain"
            value={p.tax_base}
            all={TAX_BASES.map(([id]) => id)}
            names={Object.fromEntries(TAX_BASES)}
            long
            onChange={(tax_base) => {
              set({ portfolio: { ...p, tax_base } });
            }}
          />
        </div>
        <p className={styles.hint}>
          A planned trade below the smallest, or whose fee is a larger share of it, is not listed.
          By the law, a shekel holding&apos;s cost is indexed by the CPI and a dollar holding&apos;s
          by the dollar; the tax by year uses the same base.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Risk</legend>
        <div className={styles.fields}>
          <NumberField
            label="VaR level"
            unit="%"
            value={p.var_level_pct}
            {...bounds('var_level_pct')}
            step={0.5}
            onCommit={(v) => {
              set({ portfolio: { ...p, var_level_pct: v } });
            }}
          />
          {WARNINGS.map(field)}
        </div>
        <p className={styles.hint}>
          A day ahead, on Settings › Quant&apos;s covariance window and estimator. Each warning
          shows its number beside its threshold.
        </p>
      </fieldset>
    </>
  );
}
