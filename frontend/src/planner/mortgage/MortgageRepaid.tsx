import { Card } from '../../components/Card.tsx';
import { DateField } from '../../components/DateField.tsx';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { localToday } from '../../components/lessonsView.ts';
import { useMortgageStore, type MortgageForm } from '../../store/mortgageStore.ts';
import { TRACK_TYPES } from '../../store/plannerHomeStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { inline } from '../plannerFormat.ts';
import { fieldError, useFieldProblem } from '../plannerProblem.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';

const FEE_WAYS: readonly (readonly [MortgageForm['feeWay'], string])[] = [
  ['dearer', 'The dearer of its two ways'],
  ['share', 'By the share of the loan repaid'],
  ['last', 'On the last payments alone'],
];
const AVERAGES = [
  ['published', 'The Bank of Israel’s'],
  ['typed', 'Typed'],
] as const;
const TYPES = new Map<string, string>(TRACK_TYPES);

/** What is repaid, from which track and when, and what its fee is computed with. */
export function MortgageRepaid() {
  const form = useMortgageStore((s) => s.form);
  const update = useMortgageStore((s) => s.update);
  const dayProblem = useFieldProblem('mortgage_day');
  const amountProblem = useFieldProblem('mortgage_amount');
  return (
    <Card title="The repayment" className={styles.section}>
      <div className={styles.grid}>
        <PlannerSelect
          id="planner-mortgage-track"
          className={styles.wide}
          label="Repaid from"
          value={String(form.track)}
          options={form.tracks.map(
            (t, i) =>
              [
                String(i),
                `Track ${String(i + 1)}: ${inline(TYPES.get(t.type) ?? t.type)}`,
              ] as const,
          )}
          onChange={(index) => {
            update({ track: Number(index) });
          }}
        />
        <PlannerField
          id="planner-mortgage-amount"
          label="Amount repaid ₪"
          text="Amount"
          unit="₪"
          kind="money"
          value={form.amount}
          min={1}
          max={1e12}
          disabled={form.whole}
          problem={amountProblem}
          onChange={(amount) => {
            update({ amount });
          }}
        />
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={form.whole}
            onChange={(event) => {
              update({ whole: event.target.checked });
            }}
          />
          All of the track
        </label>
        <div className={styles.inline}>
          <span>On (empty: today)</span>
          <DateField
            id="planner-mortgage-day"
            className={panel.control}
            label="Repaid on"
            value={form.day}
            min={localToday()}
            optional
            describedBy={dayProblem === null ? undefined : 'planner-mortgage-day-error'}
            onChange={(day) => {
              update({ day });
            }}
          />
          {fieldError('planner-mortgage-day', dayProblem)}
        </div>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={form.notice}
            onChange={(event) => {
              update({ notice: event.target.checked });
            }}
          />
          Ten days’ notice given
        </label>
        <PlannerSelect
          label="A shorter loan’s fee, by the bank’s choice"
          className={styles.wide}
          value={form.feeWay}
          options={FEE_WAYS}
          onChange={(feeWay) => {
            update({ feeWay });
          }}
        />
        <PlannerSelect
          id="planner-mortgage-average"
          label="Average rate of new mortgages on the day"
          text="Average rate now"
          value={form.ownAverage ? 'typed' : 'published'}
          options={AVERAGES}
          onChange={(from) => {
            update({ ownAverage: from === 'typed' });
          }}
        />
        {form.ownAverage && (
          <PlannerField
            label="Average rate on the day % a year"
            text="Rate now"
            unit="%"
            value={form.average}
            max={50}
            step={0.05}
            onChange={(average) => {
              update({ average });
            }}
          />
        )}
        <PlannerSelect
          label="Average rate of new mortgages at the grant"
          text="Average rate at the grant"
          value={form.ownGranted ? 'typed' : 'published'}
          options={AVERAGES}
          onChange={(from) => {
            update({ ownGranted: from === 'typed' });
          }}
        />
        {form.ownGranted && (
          <PlannerField
            label="Average rate at the grant % a year"
            text="Rate at the grant"
            unit="%"
            value={form.granted}
            max={50}
            step={0.05}
            onChange={(granted) => {
              update({ granted });
            }}
          />
        )}
      </div>
    </Card>
  );
}
