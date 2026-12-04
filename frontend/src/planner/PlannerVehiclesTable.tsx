import { formatDay } from '../components/calendar.ts';
import styles from './Planner.module.css';
import { percent, shekels, signedShekels } from './plannerFormat.ts';
import type { VehicleRow } from './vehicleRows.ts';

const money = (value: number | null) => (value === null ? '—' : shekels(value));

/** The market account and the savings vehicles on the same deposits (M5). */
export function PlannerVehiclesTable({ rows }: { rows: VehicleRow[] }) {
  return (
    <table className={styles.table} aria-label="Savings vehicles">
      <thead>
        <tr>
          <th>Where</th>
          <th>Deposited</th>
          <th title="A study fund's taxed part; a provident fund's money above it waits in the market account">
            Above the ceiling
          </th>
          <th>Value</th>
          <th title="Israel's tax; a tax withheld abroad on dividends is taken from every value alike">
            Tax
          </th>
          <th>Fees</th>
          <th>Net value</th>
          <th>Yearly return, net</th>
          <th>Against the account</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.vehicle}>
            <td>
              {row.vehicle}
              {row.locked_until !== null && ` (locked until ${formatDay(row.locked_until)})`}
            </td>
            <td>{money(row.deposited)}</td>
            <td>{money(row.above)}</td>
            <td>{money(row.value)}</td>
            <td>{money(row.tax)}</td>
            <td>{money(row.fees)}</td>
            <td>{shekels(row.net_value)}</td>
            <td>{percent(row.xirr_net)}</td>
            <td className={row.difference < 0 ? styles.bad : undefined}>
              {row.difference === 0 ? '—' : signedShekels(row.difference)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
