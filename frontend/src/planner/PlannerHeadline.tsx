import styles from './Planner.module.css';
import { datesIn } from '../components/calendar.ts';
import type { PlannerCard } from './PlannerCards.tsx';

/** A group of results under a heading: its title and its rows. */
export type PlannerGroup = [title: string, rows: PlannerCard[]];

const title = (note: string | undefined) => (note === undefined ? undefined : datesIn(note));

/**
 * A run's results as one headline and groups (G6): the key number with a few beside it, then each
 * group's numbers as rows. Every number the cards showed is kept, its note shown on hover.
 */
export function PlannerHeadline({
  lead,
  beside,
  groups,
}: {
  lead: PlannerCard;
  beside: PlannerCard[];
  groups: PlannerGroup[];
}) {
  return (
    <>
      <dl className={styles.headline}>
        {[lead, ...beside].map(([label, value, note], index) => (
          <div key={label} className={index === 0 ? styles.lead : undefined} title={title(note)}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <div className={styles.groups}>
        {groups.map(([name, rows]) => (
          <section key={name} className={styles.group} aria-label={name}>
            <h3 className={styles.groupTitle}>{name}</h3>
            <dl>
              {rows.map(([label, value, note]) => (
                <div key={label} title={title(note)}>
                  <dt>{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
    </>
  );
}
