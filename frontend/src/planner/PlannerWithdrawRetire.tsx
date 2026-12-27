import panel from '../components/IndicatorSettingsPanel.module.css';
import { format } from '../components/formatNumber.ts';
import type { WithdrawRetire } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerCapitalBought } from './PlannerCapitalBought.tsx';
import { PlannerField } from './PlannerField.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { CAPITAL_BOUGHT, yearsBetween } from './withdraw.ts';
import { GROUPS } from '../store/plannerFollow.ts';
import { PlannerDefaultButtons } from './PlannerDefaultButtons.tsx';

// eslint-disable-next-line no-restricted-syntax -- an input's value, to a tenth of a year (ADR 0105)
const tenth = (age: number) => Number(age.toFixed(1));

const PROVIDENT = [
  ['lump_sum', 'Lump sum'],
  ['annuity', 'Annuity'],
] as const;

interface PlannerWithdrawRetireProps {
  retire: WithdrawRetire;
  set: (changes: Partial<WithdrawRetire>) => void;
  /** The switch day: the Market tab's plan ends and the withdrawals start. */
  end: string;
  /** The withdrawal years, which "Until age" sets. */
  years: number;
  setYears: (years: number) => void;
  /** Whether the Market tab's tax base links a cost to an index. */
  base: keyof typeof CAPITAL_BOUGHT;
}

/**
 * Both phases on every realization (M6): the Market tab's deposit years run again on every start
 * of history and every world, then the withdrawals from the lots they leave.
 */
export function PlannerWithdrawRetire({
  retire,
  set,
  end,
  years,
  setYears,
  base,
}: PlannerWithdrawRetireProps) {
  const atSwitch = yearsBetween(retire.birth, end);
  return (
    <>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={retire.on}
          onChange={(event) => {
            set({ on: event.target.checked });
          }}
        />
        Run the deposit years in every realization
      </label>
      {retire.on && (
        <>
          <div className={styles.grid}>
            <PlannerField
              label="Until age"
              value={tenth(atSwitch + years)}
              min={tenth(atSwitch + 1)}
              max={tenth(atSwitch + 100)}
              step={1}
              onChange={(age) => {
                // Whole months of withdrawals, at least a year.
                setYears(Math.max(1, Math.round((age - atSwitch) * 12) / 12));
              }}
            />
            <PlannerField
              label="Capital on the first day ₪"
              unit="₪"
              text="Capital on the first day"
              kind="money"
              value={retire.capital}
              min={0}
              step={10_000}
              onChange={(capital) => {
                set({ capital });
              }}
            />
            <PlannerField
              label="Its cost share %"
              unit="%"
              text="Its cost share"
              value={retire.costShare}
              max={100}
              step={5}
              onChange={(costShare) => {
                set({ costShare });
              }}
            />
            <PlannerCapitalBought
              value={retire.bought}
              onChange={(bought) => {
                set({ bought });
              }}
            />
            <PlannerField
              label="Study fund before its lock, tax %"
              unit="%"
              text="Study fund before its lock, tax"
              value={retire.early}
              // All of a sale taxed would leave nothing to withdraw.
              max={99}
              step={1}
              onChange={(early) => {
                set({ early });
              }}
            />
            <PlannerField
              label="Retirement age"
              value={retire.retirementAge}
              min={60}
              max={75}
              step={1}
              onChange={(retirementAge) => {
                set({ retirementAge });
              }}
            />
            <PlannerSelect
              label="Provident fund taken as"
              value={retire.provident}
              options={PROVIDENT}
              onChange={(provident) => {
                set({ provident });
              }}
            />
          </div>
          <p className={styles.note}>
            Age {format(atSwitch, 'number')} on the switch day. Run history and Simulate repeat
            these deposits on every start and world; months past the data are drawn, and marked. No
            apartment while this is ticked. {retire.capital > 0 && CAPITAL_BOUGHT[base]}
          </p>
          <PlannerDefaultButtons target="withdraw" group={GROUPS.retire} />
          <PlannerLearn page="retirement">Retirement in two phases</PlannerLearn>
        </>
      )}
    </>
  );
}
