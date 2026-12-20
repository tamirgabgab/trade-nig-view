import type { Schemas } from '../api/client.ts';
import type { ScenarioResult } from '../api/planner.ts';
import { SLOTS } from '../store/plannerStore.ts';
import { objectiveLabel, objectiveValue, type ObjectiveKind } from './objective.ts';
import styles from './Planner.module.css';
import { percent, shekels } from './plannerFormat.ts';
import { PlannerTable, type PlannerColumn } from './PlannerTable.tsx';

type Ranking = Schemas['OptionRanking'];
/** An option's row: its letter and name, and its place (0 for A). */
interface Row {
  name: string;
  i: number;
}

interface PlannerRankingProps {
  /** Every option's name, A first. */
  names: readonly string[];
  kind: ObjectiveKind;
  /** The plan as entered: each option's end value and objective. */
  run?: ScenarioResult;
  /** Over the starts of history or the worlds: P(best) and P(row > column). */
  ranking?: Ranking;
  over?: 'starts' | 'worlds';
}

/**
 * Every option ranked (TY7, three or four options): for the plan as entered, each one's end
 * value and its score under the objective; over the starts of history or the worlds, the share
 * where each scores highest (a tie of k options gives each 1/k), its median score and the share
 * where it beats each other option.
 */
export function PlannerRanking({ names, kind, run, ranking, over }: PlannerRankingProps) {
  const rows: Row[] = names.map((name, i) => ({
    name: `${(SLOTS[i] ?? 'a').toUpperCase()}: ${name}`,
    i,
  }));
  const by = objectiveLabel(kind).toLowerCase();
  if (run !== undefined) {
    const scores = run.objective.all;
    const score: PlannerColumn<Row> = [`By ${by}`, (r) => objectiveValue(kind, scores[r.i] ?? 0)];
    const columns: PlannerColumn<Row>[] = [
      ['Option', (r) => r.name],
      ['End value', (r) => shekels(run.options[r.i]?.wealth ?? 0)],
      ['End value, real', (r) => shekels(run.options[r.i]?.wealth_real ?? 0)],
      ...(kind === 'end_value' ? [] : [score]),
      ['Place', (r) => String(1 + scores.filter((s) => s > (scores[r.i] ?? 0)).length)],
    ];
    return (
      <>
        <h2 className={styles.heading}>Every option</h2>
        <PlannerTable label="Every option" columns={columns} rows={rows} />
        <p className={styles.note}>
          The place is by {by}: options that tie share it. On the same money, A and B among more
          options are not A and B alone: each one tops up to the most any option spends.
        </p>
      </>
    );
  }
  if (ranking === undefined) return null;
  const columns: PlannerColumn<Row>[] = [
    ['Option', (r) => r.name],
    ['P(best)', (r) => percent(ranking.best[r.i] ?? 0)],
    [`Median, ${by}`, (r) => objectiveValue(kind, ranking.medians[r.i] ?? 0)],
    ...names.map((_, j): PlannerColumn<Row> => [
      `Beats ${(SLOTS[j] ?? 'a').toUpperCase()}`,
      (r) => (r.i === j ? '—' : percent(ranking.beats[r.i]?.[j] ?? 0)),
    ]),
  ];
  return (
    <>
      <h2 className={styles.heading}>Every option ranked</h2>
      <PlannerTable label="Every option ranked" columns={columns} rows={rows} />
      <p className={styles.note}>
        P(best): the share of the {over} where the option scores highest by {by} (a tie of several
        shares it). Beats: the share where the row’s option scores above the column’s (a tie counts
        half).
      </p>
    </>
  );
}
