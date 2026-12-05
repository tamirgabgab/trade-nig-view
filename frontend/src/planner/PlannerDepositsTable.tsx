import type { DepositRow } from '../api/planner.ts';
import styles from './Planner.module.css';
import { fx, price, shekels, signedShekels } from './plannerFormat.ts';
import { datesIn } from '../components/calendar.ts';

/** One row per deposit: what it bought and at what price, and what it is worth at the end.
 * `yearly`: taxed every year, a deposit has no tax of its own (the years have it). */
export function PlannerDepositsTable({
  deposits,
  yearly = false,
}: {
  deposits: DepositRow[];
  yearly?: boolean;
}) {
  return (
    <table className={styles.table} aria-label="Deposits">
      <thead>
        <tr>
          <th>Date</th>
          <th>Deposit</th>
          <th>Bought (price × USD/ILS)</th>
          <th>Value at the end</th>
          <th>Gross gain</th>
          {!yearly && <th>Tax</th>}
          {!yearly && <th>Net gain</th>}
        </tr>
      </thead>
      <tbody>
        {deposits.map((row, index) => (
          <tr key={index}>
            <td>{datesIn(row.date)}</td>
            <td>{shekels(row.amount)}</td>
            <td>
              {row.lots
                .map(
                  (lot) =>
                    `${lot.symbol} ${price(lot.price)}${lot.fx === 1 ? '' : ` × ${fx(lot.fx)}`}`,
                )
                .join('; ')}
            </td>
            <td>{shekels(row.value)}</td>
            <td className={row.gross_gain < 0 ? styles.bad : undefined}>
              {signedShekels(row.gross_gain)}
            </td>
            {!yearly && <td>{shekels(row.tax)}</td>}
            {!yearly && (
              <td className={row.net_gain < 0 ? styles.bad : undefined}>
                {signedShekels(row.net_gain)}
              </td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
