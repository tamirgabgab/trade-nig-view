import { Card } from '../../components/Card.tsx';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { useMortgageStore, type MortgageForm } from '../../store/mortgageStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { useFieldProblem } from '../plannerProblem.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { MortgageAverages } from './MortgageAverages.tsx';
import { MortgageDay } from './MortgageDay.tsx';
import { trackName } from './mortgageWords.ts';

const FEE_WAYS: readonly (readonly [MortgageForm['feeWay'], string])[] = [
  ['dearer', 'The dearer of its two ways'],
  ['share', 'By the share of the loan repaid'],
  ['last', 'On the last payments alone'],
];
/** What is repaid, from which track and when, and what its fee is computed with. */
export function MortgageRepaid() {
  const form = useMortgageStore((s) => s.form);
  const update = useMortgageStore((s) => s.update);
  const amountProblem = useFieldProblem('mortgage_amount');
  return (
    <Card title="The repayment" className={styles.section}>
      <div className={styles.grid}>
        <PlannerSelect
          id="planner-mortgage-track"
          className={styles.wide}
          label="Repaid from"
          value={String(form.track)}
          options={form.tracks.map((_, i) => [String(i), trackName(form.tracks, i)] as const)}
          onChange={(index) => {
            // The average rates typed are of the track that was here.
            update({ track: Number(index), ownAverage: false, ownGranted: false });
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
        <MortgageDay notice="Ten days’ notice given" />
        <PlannerSelect
          label="A shorter loan’s fee, by the bank’s choice"
          className={styles.wide}
          value={form.feeWay}
          options={FEE_WAYS}
          onChange={(feeWay) => {
            update({ feeWay });
          }}
        />
        <MortgageAverages id="planner-mortgage-average" of={form} onChange={update} />
      </div>
    </Card>
  );
}
