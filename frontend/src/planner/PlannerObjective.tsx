import panel from '../components/IndicatorSettingsPanel.module.css';
import { usePlannerStore } from '../store/plannerStore.ts';
import { PlannerField } from './PlannerField.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { INCOME, OBJECTIVE_RANGES, OBJECTIVES, type Objective } from './objective.ts';
import styles from './Planner.module.css';

/**
 * What counts as better (TY0): the Planner's one objective, in Compare's and Withdraw's forms
 * alike. Compare has no withdrawals: their objectives are greyed there, and one chosen in
 * Withdraw is scored as the end value (the run says so).
 */
export function PlannerObjective({ compare }: { compare: boolean }) {
  const objective = usePlannerStore((s) => s.compare.objective);
  const set = (changes: Partial<Objective>) => {
    usePlannerStore.getState().setCompare({ objective: { ...objective, ...changes } });
  };
  const { kind } = objective;
  const field = (key: keyof typeof OBJECTIVE_RANGES, label: string, unit?: string) => (
    <PlannerField
      label={label}
      unit={unit}
      value={objective[key]}
      min={OBJECTIVE_RANGES[key][0]}
      max={OBJECTIVE_RANGES[key][1]}
      step={key === 'years' ? 1 : 0.1}
      kind={key === 'years' ? 'count' : undefined}
      onChange={(value) => {
        set({ [key]: value });
      }}
    />
  );
  return (
    <div className={styles.grid}>
      <label className={styles.wide}>
        What counts as better
        <select
          className={panel.control}
          value={kind}
          onChange={(event) => {
            const picked = OBJECTIVES.find(([k]) => k === event.target.value);
            if (picked) set({ kind: picked[0] });
          }}
        >
          {OBJECTIVES.map(([k, name]) => (
            <option key={k} value={k} disabled={compare && INCOME.includes(k)}>
              {name}
            </option>
          ))}
        </select>
      </label>
      {kind === 'present_value' && field('discount_pct', 'Discount rate %', '%')}
      {kind === 'present_value' && field('bequest', 'Weight of what is left')}
      {kind === 'consumption' && field('gamma', 'Risk aversion γ')}
      {kind === 'drawdown' && field('penalty', 'Drawdown penalty λ')}
      {kind === 'slope' && field('years', 'Last years')}
      {kind === 'goal' && (
        <PlannerField
          label="Goal ₪ real"
          text="Goal, real"
          unit="₪"
          kind="money"
          value={objective.goal}
          onChange={(goal) => {
            set({ goal });
          }}
        />
      )}
      <p className={`${styles.note} ${styles.wide}`}>
        {compare && INCOME.includes(kind)
          ? 'Compare has no withdrawals: it scores the end value. The objective applies in Withdraw.'
          : kind === 'goal'
            ? `Each result counts as met when its real end value reaches the goal; 0: ${compare ? 'the money put in' : 'what there was on the first day'}.`
            : 'Scored on each result’s net worth in shekels of the first day, ending at its value after the exit costs and the tax (a sale at the end is not a fall).'}
      </p>
      <PlannerLearn page="what-counts-as-better">What counts as better</PlannerLearn>
    </div>
  );
}
