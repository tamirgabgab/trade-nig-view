import type { DepositRuleResult } from '../api/planner.ts';
import { format } from '../components/formatNumber.ts';
import { datesIn } from '../components/calendar.ts';
import styles from './Planner.module.css';
import { percent, shekels } from './plannerFormat.ts';
import { PlannerTable } from './PlannerTable.tsx';

type Side = DepositRuleResult['rule'];
type Row = [label: string, cell: (side: Side) => string];

/** A deposit rule beside plain deposits (TY4): what each put in, took and ended with. */
export function PlannerDepositRuleResult({ result }: { result: DepositRuleResult }) {
  const averaging = result.kind === 'value_averaging';
  const sold = result.sales.length > 0;
  const taken: Row[] = sold ? [['Sold above the path', (side) => shekels(side.taken)]] : [];
  const rows: Row[] = [
    ['Deposited', (side) => shekels(side.deposited)],
    ['Largest deposit', (side) => shekels(side.largest)],
    ...taken,
    [averaging ? 'Net value' : 'Net value, with the cash', (side) => shekels(side.net_value)],
    ['Yearly return, net', (side) => percent(side.xirr_net)],
  ];
  const name = averaging ? 'Value averaging' : 'Buy the dip';
  return (
    <>
      <h2 className={styles.heading}>Deposit rule</h2>
      <PlannerTable
        label="Deposit rule"
        columns={[
          ['', ([label]) => label],
          [name, ([, cell]) => cell(result.rule)],
          [averaging ? 'Equal deposits' : 'As typed', ([, cell]) => cell(result.plain)],
        ]}
        rows={rows}
      />
      <p className={styles.note}>
        {averaging
          ? `The rule set ${format(result.decided, 'count')} deposits; the plain side puts the same money in equal deposits on their dates.`
          : `${format(result.bought, 'count')} of ${format(result.decided, 'count')} saving days bought. Cash left ${shekels(result.cash)}, after ${shekels(result.interest)} of interest and ${shekels(result.interest_tax)} of its tax. The totals above count it; their value at the end, costs and gross return are the invested account’s.`}
      </p>
      {sold && (
        <PlannerTable
          label="Sold above the path"
          columns={[
            ['Date', (sale) => datesIn(sale.date)],
            ['Amount', (sale) => shekels(sale.amount)],
          ]}
          rows={result.sales}
        />
      )}
    </>
  );
}
