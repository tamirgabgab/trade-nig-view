import type { DepositRow } from '../api/planner.ts';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import styles from './Planner.module.css';
import { flow, sum } from './plannerColumns.ts';
import { fx, price, signedShekels } from './plannerFormat.ts';
import { PlannerTable, type PlannerColumn } from './PlannerTable.tsx';

/** A gain or a loss of each deposit: a year has their sum. */
const gain = (header: string, pick: (row: DepositRow) => number): PlannerColumn<DepositRow> => {
  const cell = (value: number) => (
    <span className={value < 0 ? styles.bad : undefined}>{signedShekels(value)}</span>
  );
  return [header, (row) => cell(pick(row)), (rows) => cell(sum(rows, pick))];
};

const COLUMNS: PlannerColumn<DepositRow>[] = [
  ['Date', (row) => datesIn(row.date)],
  flow('Deposit', (row) => row.amount),
  [
    'Bought (price × USD/ILS)',
    (row) =>
      row.lots
        .map((lot) => `${lot.symbol} ${price(lot.price)}${lot.fx === 1 ? '' : ` × ${fx(lot.fx)}`}`)
        .join('; '),
    (rows) => `${format(rows.length, 'count')} deposit${rows.length === 1 ? '' : 's'}`,
  ],
  flow('Value at the end', (row) => row.value),
  gain('Gross gain', (row) => row.gross_gain),
];
const TAXED: PlannerColumn<DepositRow>[] = [
  ...COLUMNS,
  flow('Tax', (row) => row.tax),
  gain('Net gain', (row) => row.net_gain),
];

/** One row per deposit, by its year: what it bought and at what price, and what it is worth at
 * the end. `yearly`: taxed every year, a deposit has no tax of its own (the years have it). */
export function PlannerDepositsTable({
  deposits,
  yearly = false,
}: {
  deposits: DepositRow[];
  yearly?: boolean;
}) {
  return (
    <PlannerTable
      label="Deposits"
      columns={yearly ? COLUMNS : TAXED}
      rows={deposits}
      scroll
      dayOf={(row) => row.date}
    />
  );
}
