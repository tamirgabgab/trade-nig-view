import { errorText } from '../api/client.ts';
import type { LedgerEmployer } from '../api/ledger.ts';
import { formatFraction } from '../components/formatNumber.ts';
import planner from '../planner/Planner.module.css';
import styles from './Portfolio.module.css';
import { useEmployer } from './useEmployer.ts';

const NAMES: Record<LedgerEmployer['exposure'][number]['kind'], string> = {
  employer: 'The employer',
  sector: 'Its sector',
  currency: 'Its currency',
  largest: 'Largest holding',
  top5: 'Five largest together',
};

/** How much of everything the employer is (RM10, ADR 0244): the portfolio alone, with the shares
 *  that vested, and with those that did not. Nothing is shown with no employer's shares. */
export function ExposureTable() {
  const { data, error } = useEmployer();
  if (error !== null) {
    return (
      <p className={styles.error} role="alert">
        Exposure to your employer: {errorText(error)}
      </p>
    );
  }
  if (data === undefined || data.exposure.length === 0) return null;
  return (
    <section className={styles.section} aria-label="Exposure to your employer">
      <h2 className={styles.heading}>Exposure to your employer</h2>
      <p className={styles.note}>
        The same employer pays your salary: if it stumbles, both can fall together. Shares of
        everything, before tax. A fund’s own holdings of the employer are not looked into.
      </p>
      {data.warnings.map((w) => (
        <p key={w} className={styles.warning}>
          {w}
        </p>
      ))}
      <table className={planner.table} aria-label="Exposure to your employer">
        <thead>
          <tr>
            <th scope="col">Share of</th>
            {['The portfolio', 'With what vested', 'With everything'].map((h) => (
              <th key={h} scope="col" className={styles.num}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.exposure.map((r) => (
            <tr key={`${r.kind}-${r.name ?? ''}`}>
              <th scope="row">
                {NAMES[r.kind]}
                {r.name !== null && ` (${r.name})`}
              </th>
              {r.cells.map((c, i) => (
                <td key={i} className={styles.num}>
                  {c !== null && c.name !== null && `${c.name} `}
                  {formatFraction(c?.share)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
