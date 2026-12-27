import { Card } from '../../components/Card.tsx';
import { MONTHS } from '../../components/dateSettings.ts';
import {
  useHindsightStore,
  type HindsightForm,
  type Often,
  type Rhythm,
} from '../../store/hindsightStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';

type Choice = readonly (readonly [Often, string])[];

const EVERY: Choice = [
  ['deposits', 'With every deposit'],
  ['1', 'Every month'],
  ['3', 'Every 3 months'],
  ['6', 'Every half year'],
  ['12', 'Once a year'],
  ['24', 'Once in two years'],
  ['n', 'Every so many months…'],
];
const BUY: Choice = [...EVERY, ['0', 'Once, at the start']];
const SWITCH: Choice = [...EVERY, ['0', 'Never: hold to the end']];
const IN: readonly (readonly [string, string])[] = [
  ['0', 'Counted from the first deposit'],
  ...MONTHS.map((name, k) => [String(k + 1), name] as const),
];

/** Whether the calendar has a month of its own: not on the first day or on deposits alone. */
const periodic = ({ often }: Rhythm) => often !== '0' && often !== 'deposits';

/** How often one may buy and how often one may switch (MX3a). */
export function HindsightRhythm() {
  const { buy, switch: change, month } = useHindsightStore((s) => s.form);
  const update = useHindsightStore((s) => s.update);
  const choice = (label: string, key: 'buy' | 'switch', value: Rhythm, options: Choice) => {
    const set = (changes: Partial<Rhythm>) => {
      update({ [key]: { ...value, ...changes } });
    };
    return (
      <>
        <PlannerSelect
          label={label}
          value={value.often}
          options={options}
          onChange={(often) => {
            set({ often });
          }}
        />
        {value.often === 'n' && (
          <PlannerField
            label={`${label}: months between`}
            text="Months between"
            kind="count"
            value={value.months}
            min={1}
            max={120}
            onChange={(months) => {
              set({ months });
            }}
          />
        )}
      </>
    );
  };
  return (
    <Card title="How often one may decide" className={styles.section}>
      <div className={styles.grid}>
        {choice('Buy', 'buy', buy, BUY)}
        {choice('Switch', 'switch', change, SWITCH)}
        {(periodic(buy) || periodic(change)) && (
          <PlannerSelect
            label="On the first trading day of"
            value={String(month)}
            options={IN}
            onChange={(picked) => {
              update({ month: Number(picked) });
            }}
          />
        )}
      </div>
      <p className={styles.note}>
        The first deposit’s day always counts. A deposit between two decisions waits in cash.
      </p>
    </Card>
  );
}
