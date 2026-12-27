import { Card } from '../../components/Card.tsx';
import { MONTHS } from '../../components/dateSettings.ts';
import { useHindsightStore, type Often, type Rhythm } from '../../store/hindsightStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { Limited } from './HindsightLimits.tsx';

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
const DAYS = [
  ['calendar', 'On a calendar'],
  ['best', 'On the best days, some months apart'],
] as const;
const THEN = [
  ['then', 'On the same days'],
  ['never', 'Never: hold to the end'],
] as const;
const BETWEEN = [
  ['waits', 'Waits in cash for the next one'],
  ['buys', 'Buys at once what the last one chose'],
] as const;
const IN: readonly (readonly [string, string])[] = [
  ['0', 'Counted from the first deposit'],
  ...MONTHS.map((name, k) => [String(k + 1), name] as const),
];

/** Whether the calendar has a month of its own: not on the first day or on deposits alone. */
const periodic = ({ often }: Rhythm) => often !== '0' && often !== 'deposits';

/** How often one may buy and how often one may switch, on a calendar (MX3a) or on the best days
 *  there are (MX4). */
export function HindsightRhythm() {
  const { buy, switch: change, month, limits } = useHindsightStore((s) => s.form);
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
  const { bestDays, apart, standing } = limits;
  const setLimits = (changes: Partial<typeof limits>) => {
    update({ limits: { ...limits, ...changes } });
  };
  return (
    <Card title="How often one may decide" className={styles.section}>
      <div className={styles.grid}>
        <Limited limit="apart" className={styles.wide}>
          {(off) => (
            <PlannerSelect
              label="Decide"
              value={bestDays ? 'best' : 'calendar'}
              options={DAYS}
              off={(days) => off && days === 'best'}
              onChange={(days) => {
                setLimits({ bestDays: days === 'best' });
              }}
            />
          )}
        </Limited>
        {bestDays ? (
          <>
            <PlannerField
              label="Months apart, at least"
              kind="count"
              value={apart}
              min={1}
              max={120}
              onChange={(months) => {
                setLimits({ apart: months });
              }}
            />
            <PlannerSelect
              label="Switch"
              value={change.often === '0' ? 'never' : 'then'}
              options={THEN}
              onChange={(when) => {
                update({ switch: { ...change, often: when === 'never' ? '0' : '12' } });
              }}
            />
          </>
        ) : (
          <>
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
            <Limited limit="standing" className={styles.wide}>
              {(off) => (
                <PlannerSelect
                  label="A deposit between two decisions"
                  value={standing ? 'buys' : 'waits'}
                  options={BETWEEN}
                  off={(money) => off && money === 'buys'}
                  onChange={(money) => {
                    setLimits({ standing: money === 'buys' });
                  }}
                />
              )}
            </Limited>
          </>
        )}
      </div>
      <p className={styles.note}>
        {bestDays
          ? 'The days are searched too, among the first trading days of the months. A deposit waits in cash for the next one.'
          : 'The first deposit’s day always counts.'}
      </p>
    </Card>
  );
}
