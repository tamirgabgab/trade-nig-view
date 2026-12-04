import type { TaxYearRow } from '../api/planner.ts';
import styles from './Planner.module.css';
import { shekels } from './plannerFormat.ts';

/** A plan taxed every year (M4): what each tax year sold, set off, paid and carried on. */
export function PlannerTaxYearsTable({ years }: { years: TaxYearRow[] }) {
  return (
    <table className={styles.table} aria-label="Tax by year">
      <thead>
        <tr>
          <th>Year</th>
          <th>Gains</th>
          <th>Losses</th>
          <th title="A loss carried from earlier years, set against this year's gain">Loss used</th>
          <th>Taxable</th>
          <th>Tax</th>
          <th>Dividends</th>
          <th title="Israel's, after the credit for the tax withheld abroad">Dividend tax</th>
          <th title="The dividend tax a loss of the year returned (section 92(a)(4))">Returned</th>
          <th>Loss carried on</th>
        </tr>
      </thead>
      <tbody>
        {years.map((row) => (
          <tr key={row.year}>
            <td>{row.year}</td>
            <td>{shekels(row.gains)}</td>
            <td className={row.losses < 0 ? styles.bad : undefined}>{shekels(row.losses)}</td>
            <td>{shekels(row.set_off)}</td>
            <td>{shekels(row.taxable)}</td>
            <td>
              {shekels(row.tax)}
              {row.unpaid > 0 && ` (${shekels(row.unpaid)} unpaid)`}
            </td>
            <td>{shekels(row.dividends)}</td>
            <td>{shekels(row.dividend_tax)}</td>
            <td>{shekels(row.refund)}</td>
            <td>{shekels(row.carried)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
