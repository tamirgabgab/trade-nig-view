import { errorText } from '../api/client.ts';
import { type ActionRow, type ActionStatus, useCorporateActions } from '../api/quality.ts';
import styles from './DataQualityPanel.module.css';
import { datesIn } from './calendar.ts';
import { format } from './formatNumber.ts';

const STATUS_LABEL: Record<ActionStatus, string> = {
  match: 'Agree',
  date: 'Dates differ',
  amount: 'Amounts differ',
  only_alpaca: 'Only Alpaca',
  only_yahoo: 'Only Yahoo',
};

function value(row: ActionRow, x: number | null): string {
  if (x === null) return '—';
  if (row.kind !== 'split') return format(x, 'money', { yours: false }); // a dividend per share
  return `×${format(x, Number.isInteger(x) ? 'count' : 'ratio')}`;
}

function day(row: ActionRow): string {
  const { alpacaDate: a, yahooDate: y } = row;
  return datesIn(a !== null && y !== null && a !== y ? `${a} / ${y}` : (a ?? y ?? ''));
}

/**
 * Alpaca's corporate actions against Yahoo's dividends and splits since 2016 (A4b, ADR 0061):
 * the disagreements first, then the rest, newest first; and the symbol's other actions. Shown for
 * US stocks and ETFs with Alpaca only.
 */
export function CorporateActionsSection({ symbol }: { symbol: string }) {
  const check = useCorporateActions(symbol);
  if (check.isError) {
    return (
      <section aria-label="Corporate actions">
        <h3 className={styles.heading}>Corporate actions</h3>
        <p className={styles.note}>{errorText(check.error)}</p>
      </section>
    );
  }
  const c = check.data;
  if (c === undefined) {
    return check.isFetching ? <p className={styles.note}>Checking corporate actions…</p> : null;
  }
  if (c === null) return null;
  const rows = [...c.rows].sort(
    (a, b) => Number(a.status === 'match') - Number(b.status === 'match'),
  );
  return (
    <section aria-label="Corporate actions">
      <h3 className={styles.heading}>Corporate actions</h3>
      <p className={styles.note}>
        {c.disagreements === 0
          ? `Alpaca and Yahoo agree on all ${String(c.rows.length)} dividends and splits`
          : `Alpaca and Yahoo disagree on ${String(c.disagreements)} of ${String(c.rows.length)} dividends and splits`}{' '}
        from {datesIn(c.start)} to {datesIn(c.end)}. Dividends per share of today, after later
        splits; nothing is corrected.
      </p>
      {rows.length > 0 && (
        <table className={styles.table} aria-label="Dividends and splits">
          <thead>
            <tr>
              {['Ex date', 'Kind', 'Alpaca', 'Yahoo', ''].map((h, k) => (
                <th key={k} scope="col">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={`${row.kind}|${row.alpacaDate ?? ''}|${row.yahooDate ?? ''}`}
                className={row.status === 'match' ? undefined : styles.off}
              >
                <th scope="row">{day(row)}</th>
                <td>{row.kind}</td>
                <td>{value(row, row.alpaca)}</td>
                <td>{value(row, row.yahoo)}</td>
                <td>{STATUS_LABEL[row.status]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {c.other.length > 0 && (
        <ul className={styles.list} aria-label="Other corporate actions">
          {c.other.map((o, k) => (
            <li key={k} className={styles.series}>
              <span className={styles.name}>{o.type.replaceAll('_', ' ')}</span>
              <span className={styles.source}>{datesIn(o.date ?? '')}</span>
              <span className={styles.detail}>{o.detail}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
