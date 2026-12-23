import {
  ABOVE,
  WHOLE,
  GUARD_RULE_IDS,
  GUARD_RULES,
  PORTFOLIO_RANGES,
  type PortfolioSettings as Knobs,
} from '../store/portfolioSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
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
  { key: 'warn_drift_pct', label: 'A group farther from its target than', unit: '%', step: 1 },
];

function bounds(key: Numeric) {
  const [lo, hi] = PORTFOLIO_RANGES[key];
  return { ...(ABOVE.has(key) ? { above: lo } : { min: lo }), max: hi };
}

/**
 * Settings › Portfolio (XY14 and XY15, ADR 0194): the rebalancing plan's smallest trade and
 * largest fee share, the VaR's level, and the Risk tab's rules, with the ones that send a message
 * when crossed (RM4, ADR 0228). The tax is Settings › Tax's; an account's fee and tax exemption
 * are its own (Fees & tax on the page).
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
        // The server refuses the whole settings for a fraction of a day or a month.
        const kept = WHOLE.has(f.key) ? Math.round(v) : v;
        set({ portfolio: { ...p, [f.key]: kept } satisfies Knobs });
      }}
    />
  );
  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Rebalancing plan</legend>
        <div className={styles.fields}>{PLAN.map(field)}</div>
        <p className={styles.hint}>
          A planned trade below the smallest, or whose fee is a larger share of it, is not listed.
          Its tax is by Settings › Tax.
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
          A day ahead, on Settings › Quant&apos;s covariance window and estimator. Each rule shows
          its number beside its threshold.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Messages</legend>
        {GUARD_RULE_IDS.map((id) => (
          <label key={id} className={panel.check}>
            <input
              type="checkbox"
              checked={p.guard_rules.includes(id)}
              onChange={(event) => {
                const on = event.target.checked;
                const guard_rules = GUARD_RULE_IDS.filter((r) =>
                  r === id ? on : p.guard_rules.includes(r),
                );
                set({ portfolio: { ...p, guard_rules } });
              }}
            />
            {GUARD_RULES[id]}
          </label>
        ))}
        <p className={styles.hint}>
          Once a day, after New York&apos;s close, a rule that was crossed writes one message to
          Notifications and to Today.
        </p>
        <div className={styles.fields}>
          {field({
            key: 'guard_band_pct',
            label: 'Again only once below by',
            unit: '%',
            step: 0.5,
          })}
          {field({
            key: 'typed_days',
            label: 'A typed balance or price is old after',
            unit: 'days',
            step: 1,
          })}
        </div>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={p.guard_telegram}
            onChange={(event) => {
              set({ portfolio: { ...p, guard_telegram: event.target.checked } });
            }}
          />
          Telegram too
        </label>
        <p className={styles.hint}>
          Telegram&apos;s message says that a rule was crossed and nothing else: no amount, no
          security and no account. It needs Settings › Notifications&apos; Telegram.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Theses</legend>
        <div className={styles.fields}>
          {field({ key: 'thesis_months', label: 'Review a thesis after', unit: 'months', step: 1 })}
        </div>
        <p className={styles.hint}>
          The day offered when a thesis is written, and when it still holds. From that day Today
          asks to look at it again; no message is sent.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Goals</legend>
        <div className={styles.fields}>
          {field({ key: 'goal_odds_pct', label: 'Odds a goal should have', unit: '%', step: 5 })}
          {field({
            key: 'goal_real_pct',
            label: 'Cautious yearly growth above prices',
            unit: '%',
            step: 0.5,
          })}
        </div>
        <p className={styles.hint}>
          The Goals tab shows the monthly deposit that gives these odds. Its cautious row keeps the
          past’s swings but not its luck: the average growth is this one, unless the past’s was
          lower.
        </p>
      </fieldset>
    </>
  );
}
