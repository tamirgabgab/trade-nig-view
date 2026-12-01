import { errorText } from '../api/client.ts';
import { useActionsSummary } from '../api/quality.ts';
import { useChartStore } from '../store/chartStore.ts';
import styles from './DataQualityPanel.module.css';

/**
 * The corporate-actions check of every US stock and ETF in one table (E1, ADR 0066): what the
 * backfill queue stored (it checks each symbol once a day), the disagreements first. A click
 * charts the symbol, whose own section above lists each dividend and split.
 */
export function ActionsSummarySection() {
  const summary = useActionsSummary();
  const setSymbol = useChartStore((s) => s.setSymbol);
  const data = summary.data;
  if (summary.isError) {
    return (
      <section aria-label="Corporate actions of every symbol">
        <h3 className={styles.heading}>Corporate actions, every symbol</h3>
        <p className={styles.note}>{errorText(summary.error)}</p>
      </section>
    );
  }
  if (data === undefined || data.rows.length === 0) return null;
  // The rows that need a look first: a disagreement, then a failed check; the rest as listed.
  const weight = (r: (typeof data.rows)[number]) =>
    r.disagreements > 0 ? 0 : r.error !== null ? 1 : 2;
  const rows = [...data.rows].sort((a, b) => weight(a) - weight(b));
  const checked = data.rows.filter((r) => r.checked !== null).length;
  const disagree = data.rows.filter((r) => r.disagreements > 0).length;
  return (
    <section aria-label="Corporate actions of every symbol">
      <h3 className={styles.heading}>Corporate actions, every symbol</h3>
      <p className={styles.note}>
        {data.enabled
          ? `${String(checked)} of ${String(data.rows.length)} US stocks and ETFs checked, ${String(disagree)} with a disagreement. Each is checked once a day.`
          : 'Not checked: the check needs alpaca and yahoo in DATA_PROVIDERS.'}{' '}
        Tel Aviv shares, indices, futures and currencies are not checked: Alpaca does not list them.
      </p>
      <table className={styles.table} aria-label="Corporate actions by symbol">
        <thead>
          <tr>
            {['Symbol', 'Checked', 'Dividends', 'Splits', 'Disagree'].map((h) => (
              <th key={h} scope="col">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.symbol}
              className={row.disagreements > 0 || row.error !== null ? styles.off : undefined}
            >
              <th scope="row">
                <button
                  type="button"
                  className={styles.symbol}
                  title="Chart it to see each dividend and split"
                  onClick={() => {
                    setSymbol(row.symbol);
                  }}
                >
                  {row.display}
                </button>
              </th>
              {row.error !== null ? (
                <td colSpan={4} className={styles.rowError}>
                  {row.error}
                </td>
              ) : row.checked === null ? (
                <td colSpan={4}>not yet</td>
              ) : (
                <>
                  <td>{row.checked}</td>
                  <td>{row.dividends}</td>
                  <td>{row.splits}</td>
                  <td>{row.disagreements}</td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
