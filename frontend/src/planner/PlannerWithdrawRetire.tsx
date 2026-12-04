import panel from '../components/IndicatorSettingsPanel.module.css';
import { DateField } from '../components/DateField.tsx';
import type { WithdrawRetire } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerField } from './PlannerField.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { yearsBetween } from './withdraw.ts';

interface PlannerWithdrawRetireProps {
  retire: WithdrawRetire;
  set: (changes: Partial<WithdrawRetire>) => void;
  /** The switch day: the Market tab's plan ends and the withdrawals start. */
  end: string;
  /** The withdrawal years, which "Until age" sets. */
  years: number;
  setYears: (years: number) => void;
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
            <label>
              Born on
              <DateField
                label="Born on"
                className={panel.control}
                value={retire.birth}
                onChange={(birth) => {
                  set({ birth });
                }}
              />
            </label>
            <PlannerField
              label="Until age"
              value={Number((atSwitch + years).toFixed(1))}
              min={Number((atSwitch + 1).toFixed(1))}
              max={Number((atSwitch + 100).toFixed(1))}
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
          </div>
          <p className={styles.note}>
            Run history and Simulate repeat these deposits on every start and world, then withdraw
            from the lots they built; each savings vehicle runs alone beside the account. Age{' '}
            {Number(atSwitch.toFixed(1))} on the switch day (a provident fund is untaxed from 60).
            Months past the data are drawn, and marked. Run is the Market tab’s plan alone, without
            the capital. No apartment: its section is hidden while this is ticked.
          </p>
          <PlannerLearn page="retirement">Retirement in two phases</PlannerLearn>
        </>
      )}
    </>
  );
}
