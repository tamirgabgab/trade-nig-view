import { DateField } from '../../components/DateField.tsx';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { localToday } from '../../components/lessonsView.ts';
import { useMortgageStore } from '../../store/mortgageStore.ts';
import styles from '../Planner.module.css';
import { fieldError, useFieldProblem } from '../plannerProblem.tsx';

/** The day the loan, or a part of it, is repaid, and whether the bank knew ahead. */
export function MortgageDay({ notice: text }: { notice: string }) {
  const { day, notice } = useMortgageStore((s) => s.form);
  const update = useMortgageStore((s) => s.update);
  const problem = useFieldProblem('mortgage_day');
  return (
    <>
      <div className={styles.inline}>
        <span>On (empty: today)</span>
        <DateField
          id="planner-mortgage-day"
          className={panel.control}
          label="Repaid on"
          value={day}
          min={localToday()}
          optional
          describedBy={problem === null ? undefined : 'planner-mortgage-day-error'}
          onChange={(next) => {
            update({ day: next });
          }}
        />
        {fieldError('planner-mortgage-day', problem)}
      </div>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={notice}
          onChange={(event) => {
            update({ notice: event.target.checked });
          }}
        />
        {text}
      </label>
    </>
  );
}
