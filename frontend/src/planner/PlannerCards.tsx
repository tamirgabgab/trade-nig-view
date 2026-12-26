import styles from './Planner.module.css';
import { datesIn } from '../components/calendar.ts';
import { useFitLine } from '../components/useFitLine.ts';

/** A result: its label, its value, a note shown on hover, and a short line shown under the value
 *  (what the value counts, so the value itself stays one number on one line, UT1). */
export type PlannerCard = [
  label: string,
  value: string,
  note?: string | undefined,
  caption?: string | undefined,
];

export function PlannerCards({ cards }: { cards: PlannerCard[] }) {
  const ref = useFitLine<HTMLDListElement>();
  return (
    <dl ref={ref} className={styles.cards}>
      {cards.map(([label, value, note, caption]) => (
        <div
          key={label}
          className={styles.card}
          title={note === undefined ? undefined : datesIn(note)}
        >
          <dt>{label}</dt>
          <dd data-line>{value}</dd>
          {caption !== undefined && <dd className={styles.caption}>{caption}</dd>}
        </div>
      ))}
    </dl>
  );
}
