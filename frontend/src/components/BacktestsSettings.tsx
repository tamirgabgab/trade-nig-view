import {
  CALC_RANGES,
  SIZING_KINDS,
  SPREADS,
  START_PROFILES,
  type Backtests,
  type StrategySizing,
} from '../store/calcSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

const SPREAD_NAMES: Record<Backtests['spread'], string> = {
  quoted: 'Quoted (bid-ask)',
  paid: 'Paid by trades',
  off: 'Off',
};
const SIZING_NAMES: Record<StrategySizing['kind'], string> = {
  equity: 'A share of the equity (%)',
  units: 'Fixed units',
  money: 'Fixed money',
  risk: 'Fixed risk at the stop (% of the equity)',
  volatility: 'Volatility target (% a year)',
};
const PROFILE_NAMES: Record<Backtests['profile'], string> = {
  day: 'Day',
  swing: 'Swing',
  position: 'Position',
  long_term: 'Long-term',
  last: 'The last one',
};
/** The costs, in the order of the Strategy tab's form. */
const COSTS: {
  key: 'cost_pct' | 'crypto_cost_pct' | 'slippage_bps' | 'per_unit' | 'per_fill';
  label: string;
  text: string;
  unit?: string;
  step: number;
}[] = [
  { key: 'cost_pct', label: 'Commission % a fill', text: 'Commission', unit: '%', step: 0.01 },
  {
    key: 'crypto_cost_pct',
    label: 'A coin’s commission % a fill',
    text: 'A coin’s commission',
    unit: '%',
    step: 0.01,
  },
  { key: 'slippage_bps', label: 'Slippage, bps', text: 'Slippage', unit: 'bps', step: 1 },
  { key: 'per_unit', label: 'Commission a unit', text: 'Commission a unit', step: 0.005 },
  { key: 'per_fill', label: 'Commission a fill', text: 'Commission a fill', step: 1 },
];

/**
 * Settings › Backtests (DEF6, ADR 0131): what the run forms open with (Strategy, Practice, a new
 * agent), a new strategy's sizing, and the profile at start-up. A form follows these until one
 * of its costs is typed; its Save as my default writes them here.
 */
export function BacktestsSettings() {
  const b = useSettingsStore((s) => s.backtests);
  const setAll = useSettingsStore((s) => s.set);
  const set = (patch: Partial<Backtests>) => {
    setAll({ backtests: { ...b, ...patch } });
  };
  const sizing = (patch: Partial<StrategySizing>) => {
    set({ sizing: { ...b.sizing, ...patch } });
  };
  const percent = b.sizing.kind === 'equity' || b.sizing.kind === 'risk';

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Capital and costs</legend>
        <div className={styles.fields}>
          <NumberField
            label="Capital"
            kind="money"
            value={b.capital}
            above={CALC_RANGES.capital[0]}
            max={CALC_RANGES.capital[1]}
            step={1000}
            onCommit={(capital) => {
              set({ capital });
            }}
          />
          {COSTS.map((c) => (
            <NumberField
              key={c.key}
              label={c.label}
              text={c.text}
              unit={c.unit}
              value={b[c.key]}
              min={CALC_RANGES[c.key][0]}
              max={CALC_RANGES[c.key][1]}
              step={c.step}
              onCommit={(v) => {
                set({ [c.key]: v });
              }}
            />
          ))}
        </div>
        <SettingChoice
          id="backtests-spread"
          long
          label="Measured spread"
          value={b.spread}
          all={SPREADS}
          names={SPREAD_NAMES}
          onChange={(spread) => {
            set({ spread });
          }}
        />
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={b.auction_fills}
            onChange={(event) => {
              set({ auction_fills: event.target.checked });
            }}
          />
          Auction fills
        </label>
        <p className={styles.hint}>
          In the symbol&apos;s currency. The Strategy tab, Practice and a new agent open with these;
          a coin pays its own commission.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>A new strategy</legend>
        <SettingChoice
          id="backtests-sizing"
          long
          label="Sizing"
          value={b.sizing.kind}
          all={SIZING_KINDS}
          names={SIZING_NAMES}
          onChange={(kind) => {
            sizing({ kind, value: kind === 'equity' ? 100 : kind === 'risk' ? 1 : b.sizing.value });
          }}
        />
        <NumberField
          label="Sizing value"
          unit={percent || b.sizing.kind === 'volatility' ? '%' : undefined}
          value={b.sizing.value}
          above={0}
          max={percent ? 100 : 1e12}
          step={1}
          onCommit={(value) => {
            sizing({ value });
          }}
        />
        <p className={styles.hint}>
          A saved strategy keeps its own. The Trade plan&apos;s sizing is in Settings › Day trading.
        </p>
        <SettingChoice
          id="backtests-profile"
          label="Profile at start-up"
          value={b.profile}
          all={START_PROFILES}
          names={PROFILE_NAMES}
          onChange={(profile) => {
            set({ profile });
          }}
        />
      </fieldset>
    </>
  );
}
