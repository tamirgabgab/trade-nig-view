import {
  FUND_RANGES,
  INFLATION_MODES,
  PLANNER_RANGES,
  PROVIDENTS,
  WHOLE,
  type FundTerms,
  type PlannerRanged,
  type PlannerSettings as Planner,
} from '../store/plannerSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { OBJECTIVE_RANGES, OBJECTIVES } from '../planner/objective.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

/** The two maxima the backend keeps below, not at: the field stops one step short. */
const SHORT_OF: Partial<Record<PlannerRanged, number>> = {
  inflation_persistence: 0.99,
  early_study_tax_pct: 99,
};

/**
 * Settings › Planner (DEF8, ADR 0138): the worlds, seed and block of a run, the inflation it
 * assumes, a new plan's taxes and funds, and the background threshold. A plan's forms follow
 * these until a value is typed there; a saved plan opens with its own, and each run returns the
 * values it used.
 */
export function PlannerSettings() {
  const p = useSettingsStore((s) => s.planner);
  const setAll = useSettingsStore((s) => s.set);
  const set = (patch: Partial<Planner>) => {
    setAll({ planner: { ...p, ...patch } });
  };
  const number = (
    key: PlannerRanged,
    label: string,
    step: number,
    extra: { unit?: string; text?: string } = {},
  ) => (
    <NumberField
      label={label}
      text={extra.text ?? label}
      unit={extra.unit}
      kind={WHOLE.includes(key) ? 'count' : undefined}
      value={p[key]}
      min={PLANNER_RANGES[key][0]}
      max={SHORT_OF[key] ?? PLANNER_RANGES[key][1]}
      step={step}
      onCommit={(v) => {
        set({ [key]: WHOLE.includes(key) ? Math.round(v) : v });
      }}
    />
  );
  const fund = (which: 'study_fund' | 'provident_fund', name: string) => {
    const terms = p[which];
    const field = (key: keyof FundTerms, label: string, step: number, unit: string) => (
      <NumberField
        label={`${name} ${label}`}
        text={label}
        unit={unit}
        value={terms[key]}
        min={FUND_RANGES[key][0]}
        max={FUND_RANGES[key][1]}
        step={step}
        onCommit={(v) => {
          set({ [which]: { ...terms, [key]: v } });
        }}
      />
    );
    return (
      <fieldset className={styles.group}>
        <legend className={panel.label}>{name}</legend>
        <div className={styles.fields}>
          {field('ceiling', 'Ceiling', 100, '₪')}
          {field('management_pct', 'Management fee', 0.05, '%')}
          {field('deposit_pct', 'Deposit fee', 0.05, '%')}
        </div>
      </fieldset>
    );
  };

  const objective = (
    key: keyof typeof OBJECTIVE_RANGES,
    label: string,
    step: number,
    unit?: string,
  ) => (
    <NumberField
      label={label}
      text={unit ? label.replace(` ${unit}`, '') : label}
      unit={unit}
      kind={key === 'years' ? 'count' : undefined}
      value={p.objective[key]}
      min={OBJECTIVE_RANGES[key][0]}
      max={OBJECTIVE_RANGES[key][1]}
      step={step}
      onCommit={(v) => {
        set({ objective: { ...p.objective, [key]: key === 'years' ? Math.round(v) : v } });
      }}
    />
  );

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Worlds</legend>
        <div className={styles.fields}>
          {number('worlds', 'Worlds', 100)}
          {number('retire_worlds', 'Retire worlds', 100)}
          {number('seed', 'Seed', 1)}
          {number('block_months', 'Block, months', 1)}
          {number('background_from_worlds', 'Background from worlds', 100)}
        </div>
        <p className={styles.hint}>
          Compare and Withdraw draw this many worlds, Retire its own; the same seed gives the same
          worlds. A run of this many worlds or more goes to the background with progress and Cancel
          (0: always).
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Inflation</legend>
        <SettingChoice
          id="settings-planner-inflation"
          label="Inflation source"
          value={p.inflation_mode}
          all={INFLATION_MODES}
          names={{ assumed: 'Assumed', historical: 'Actual CPI (from 1994)' }}
          onChange={(inflation_mode) => {
            set({ inflation_mode });
          }}
        />
        <div className={styles.fields}>
          {number('inflation_mean_pct', 'Inflation mean %', 0.1, {
            unit: '%',
            text: 'Inflation mean',
          })}
          {number('inflation_sd_pct', 'Inflation σ %', 0.1, { unit: '%', text: 'Inflation σ' })}
          {number('inflation_persistence', 'Inflation persistence', 0.05)}
        </div>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Taxes</legend>
        <div className={styles.fields}>
          {number('gains_tax_pct', 'Gains tax %', 1, { unit: '%', text: 'Gains tax' })}
          {number('dividend_tax_pct', 'Dividend tax %', 1, { unit: '%', text: 'Dividend tax' })}
          {number('early_study_tax_pct', 'Early study-fund tax %', 1, {
            unit: '%',
            text: 'Early study-fund tax',
          })}
        </div>
      </fieldset>
      {fund('study_fund', 'Study fund')}
      {fund('provident_fund', 'Provident fund')}
      <fieldset className={styles.group}>
        <legend className={panel.label}>Retirement</legend>
        <div className={styles.fields}>{number('retirement_age', 'Retirement age', 1)}</div>
        <SettingChoice
          id="settings-planner-provident"
          label="Provident fund at retirement"
          value={p.provident}
          all={PROVIDENTS}
          names={{ lump_sum: 'Lump sum', annuity: 'Annuity' }}
          onChange={(provident) => {
            set({ provident });
          }}
        />
        <p className={styles.hint}>
          A new plan opens with these; a saved plan keeps its own. Save as my default on a plan’s
          form writes here.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>What counts as better</legend>
        <SettingChoice
          id="settings-planner-objective"
          label="Objective"
          long
          value={p.objective.kind}
          all={OBJECTIVES.map(([kind]) => kind)}
          names={Object.fromEntries(OBJECTIVES)}
          onChange={(kind) => {
            set({ objective: { ...p.objective, kind } });
          }}
        />
        <div className={styles.fields}>
          {objective('discount_pct', 'Discount rate %', 0.1, '%')}
          {objective('bequest', 'Weight of what is left', 0.1)}
          {objective('gamma', 'Risk aversion γ', 0.5)}
          {objective('penalty', 'Drawdown penalty λ', 0.1)}
          {objective('years', 'Slope over last years', 1)}
        </div>
        <p className={styles.hint}>
          A new scenario scores Compare and Withdraw by this; a saved scenario keeps its own.
        </p>
      </fieldset>
    </>
  );
}
