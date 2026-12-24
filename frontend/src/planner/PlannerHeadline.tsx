import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { localToday } from '../components/lessonsView.ts';
import {
  usePlannerBaselineStore,
  type BaselineTab,
  type Headline,
} from '../store/plannerBaselineStore.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import type { PlannerCard } from './PlannerCards.tsx';

/** A group of results under a heading: its title and its rows. */
export type PlannerGroup = [title: string, rows: PlannerCard[]];

/** A number of the headline: its card, the value itself, and how its change from another run's is
 *  written (`thenRate`: that run's ₪ per $). */
export type HeadlineNumber = [
  card: PlannerCard,
  value: number | null,
  change: (now: number, then: number, thenRate: number | null) => string,
];

const title = (note: string | undefined) => (note === undefined ? undefined : datesIn(note));

/**
 * A run's results as one headline and groups (G6): the key number (the first) with a few beside
 * it, then each group's numbers as rows. Every number the cards showed is kept, its note shown on
 * hover. Under each headline number, its difference from the run the user kept as the tab's and
 * the option's baseline, or else from the run before this one (UI1, ADR 0254).
 */
export function PlannerHeadline({
  tab,
  numbers,
  rate = null,
  before,
  groups,
}: {
  tab: BaselineTab;
  numbers: HeadlineNumber[];
  /** The run's last ₪ per $, kept with a baseline. */
  rate?: number | null | undefined;
  /** The headline of the run before this one; null: the first run. */
  before: Headline | null;
  groups: PlannerGroup[];
}) {
  const id = usePlannerStore((s) => `${tab}:${s.slot}` as const);
  const baseline = usePlannerBaselineStore((s) => s.kept[id]);
  const { set } = usePlannerBaselineStore.getState();
  const values = numbers.map(([, value]) => value);
  const isBaseline = baseline?.values.every((value, i) => value === values[i]) === true;
  const against = isBaseline ? null : (baseline ?? before);
  return (
    <>
      <dl className={styles.headline}>
        {numbers.map(([[label, text, note], value, change], index) => {
          const then = against?.values[index] ?? null;
          return (
            <div key={label} className={index === 0 ? styles.lead : undefined} title={title(note)}>
              <dt>{label}</dt>
              <dd>{text}</dd>
              {value !== null && against !== null && then !== null && (
                <dd className={styles.change}>{change(value, then, against.rate)}</dd>
              )}
            </div>
          );
        })}
      </dl>
      <div className={styles.against}>
        {(baseline !== undefined || against !== null) && (
          <span>
            {baseline === undefined
              ? 'Under each number: the difference from the previous run.'
              : isBaseline
                ? `This run is the baseline, kept on ${datesIn(baseline.day)}.`
                : `Under each number: the difference from the baseline kept on ${datesIn(baseline.day)}.`}
          </span>
        )}
        {!isBaseline && (
          <Button
            size="sm"
            title="Set the next runs against this one, until it is cleared"
            onClick={() => {
              set(id, { day: localToday(), values, rate });
            }}
          >
            Keep as baseline
          </Button>
        )}
        {baseline !== undefined && (
          <Button
            size="sm"
            onClick={() => {
              set(id, null);
            }}
          >
            Clear baseline
          </Button>
        )}
      </div>
      <div className={styles.groups}>
        {groups.map(([name, rows]) => (
          <section key={name} className={styles.group}>
            <h2 className={styles.groupTitle}>{name}</h2>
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
