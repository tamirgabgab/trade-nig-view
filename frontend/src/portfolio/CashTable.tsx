import type { LedgerHoldings } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import planner from '../planner/Planner.module.css';
import { ExportButtons } from './ExportButtons.tsx';
import { cashTable } from './ledgerTables.ts';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';

/** The cash of each account by currency, and the balances that value a fund. */
export function CashTable({
  cash,
  balances,
  accountOf,
}: {
  cash: readonly LedgerHoldings['cash'][number][];
  balances: readonly LedgerHoldings['balances'][number][];
  accountOf: (id: number) => string;
}) {
  return (
    <section className={styles.section} aria-label="Cash and balances">
      <div className={styles.headingRow}>
        <h2 className={styles.heading}>Cash and balances</h2>
        <div className={styles.headingTools}>
          {cash.length + balances.length > 0 && (
            <ExportButtons
              name="Cash and balances"
              file={['cash-and-balances']}
              table={() => cashTable(cash, balances, accountOf)}
            />
          )}
        </div>
      </div>
      <table className={planner.table} aria-label="Cash and balances">
        <thead>
          <tr>
            <th scope="col">Account</th>
            <th scope="col">What</th>
            <th scope="col" className={styles.num}>
              Amount
            </th>
          </tr>
        </thead>
        <tbody>
          {cash.map((c) => (
            <tr key={`${String(c.account_id)}-${c.currency}`}>
              <td>{accountOf(c.account_id)}</td>
              <td>Cash in {c.currency}</td>
              <td className={styles.num}>{money(c.amount, c.currency)}</td>
            </tr>
          ))}
          {balances.map((b) => (
            <tr key={`b-${String(b.account_id)}`}>
              <td>{accountOf(b.account_id)}</td>
              <td>Balance on {formatDay(b.day)}</td>
              <td className={styles.num}>{money(b.amount, b.currency)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
