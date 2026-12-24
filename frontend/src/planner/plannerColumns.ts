import { shekels } from './plannerFormat.ts';
import type { PlannerColumn } from './PlannerTable.tsx';

/** What `pick` gives, added up over the rows. */
export const sum = <T>(rows: T[], pick: (row: T) => number): number =>
  rows.reduce((total, row) => total + pick(row), 0);

/** An amount of each row: a year has their sum. */
export const flow = <T>(header: string, pick: (row: T) => number): PlannerColumn<T> => [
  header,
  (row) => shekels(pick(row)),
  (rows) => shekels(sum(rows, pick)),
];

/** An amount as it stands on each row's day: a year has its last. */
export const level = <T>(header: string, pick: (row: T) => number): PlannerColumn<T> => [
  header,
  (row) => shekels(pick(row)),
  (rows) => rows.slice(-1).map((row) => shekels(pick(row))),
];
