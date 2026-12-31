import { Card } from '../../components/Card.tsx';
import { useMortgageStore } from '../../store/mortgageStore.ts';
import { useSettingsStore } from '../../store/settingsStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';

const RATES = [
  ['stays', 'Stays as it is today'],
  ['typed', 'Typed'],
] as const;

/** What the years ahead are assumed to bring; `invests`: with what an investment makes in them. */
export function MortgageAssumed({ invests }: { invests: boolean }) {
  const { yearly, inflation, tax, ownRate, rate } = useMortgageStore((s) => s.form);
  const update = useMortgageStore((s) => s.update);
  const settings = useSettingsStore((s) => s.planner.gains_tax_pct);
  return (
    <Card title="The years ahead" className={styles.section}>
      <div className={styles.grid}>
        {invests && (
          <>
            <PlannerField
              label="The money invested earns % a year"
              text="Investing earns, after fees"
              unit="%"
              value={yearly}
              min={-50}
              max={100}
              step={0.5}
              onChange={(next) => {
                update({ yearly: next });
              }}
            />
            <PlannerField
              label="Tax on the real gain %"
              unit="%"
              value={tax ?? settings}
              max={100}
              onChange={(next) => {
                update({ tax: next });
              }}
            />
          </>
        )}
        <PlannerField
          label="Prices rise % a year"
          unit="%"
          value={inflation}
          min={-20}
          max={100}
          step={0.1}
          onChange={(next) => {
            update({ inflation: next });
          }}
        />
        <PlannerSelect
          label="Bank of Israel rate from the repayment on"
          text="Bank of Israel rate"
          value={ownRate ? 'typed' : 'stays'}
          options={RATES}
          onChange={(mode) => {
            update({ ownRate: mode === 'typed' });
          }}
        />
        {ownRate && (
          <PlannerField
            label="Bank of Israel rate after the repayment %"
            text="After the repayment"
            unit="%"
            value={rate}
            max={50}
            step={0.25}
            onChange={(next) => {
              update({ rate: next });
            }}
          />
        )}
      </div>
      <p className={styles.note}>
        Prices rise 2% a year here unless you change it, and not by the Planner’s own inflation.
        Prime is the Bank of Israel rate + 1.5%.
      </p>
    </Card>
  );
}
