import { useLedgerTransactions, type LedgerAccount } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { amountsIn, format, plural } from '../components/formatNumber.ts';
import { localToday } from '../components/lessonsView.ts';
import { byYear } from '../planner/byYear.ts';
import { Failed } from '../portfolio/Failed.tsx';
import { KIND_LABELS, money, unitPrice, unitsText } from '../portfolio/ledgerView.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Phone.module.css';

/** What was bought, sold, received and paid (PH4), to read: the newest first, a year at a time,
 *  two lines each. A tap opens the page of its day. */
export function PhoneTransactions({
  account,
  accounts,
}: {
  account: number | null;
  accounts: readonly LedgerAccount[];
}) {
  const { data, error } = useLedgerTransactions();
  const today = localToday();
  const rows = (data ?? []).filter((t) => account === null || t.account_id === account);
  const many = account === null && accounts.length > 1;
  return (
    <section aria-label="Transactions">
      <h2 className={styles.heading}>Transactions</h2>
      <Failed error={error} />
      {data !== undefined && rows.length === 0 && <p>None yet.</p>}
      {[...byYear(rows, (t) => t.day)].map(([year, within], i) => (
        <details key={year} open={i === 0}>
          <summary>
            {year} · {plural(within.length, 'transaction')}
          </summary>
          <ul className={styles.lines}>
            {within.map((t) => (
              <li key={t.id}>
                <button
                  type="button"
                  className={`${styles.line} ${styles.trade}`}
                  disabled={t.day > today} // typed ahead: its day has no page yet
                  onClick={() => {
                    useUiStore.getState().openPage('day', t.day);
                  }}
                >
                  <span>
                    {KIND_LABELS[t.kind]} {t.symbol}
                  </span>
                  <strong>{t.amount !== null && money(t.amount, t.currency)}</strong>
                  <small>
                    {formatDay(t.day)}
                    {t.units !== null && ` · ${unitsText(t.units)}`}
                    {t.price !== null && ` × ${unitPrice(t.price, t.currency)}`}
                    {t.ratio !== null && ` · ×${format(t.ratio, 'ratio')}`}
                    {t.to_currency !== null && ` · → ${money(t.to_amount, t.to_currency)}`}
                    {t.fee !== 0 && ` · commission ${money(t.fee, t.currency)}`}
                    {t.tax !== 0 && ` · tax ${money(t.tax, t.currency)}`}
                    {many && ` · ${accounts.find((a) => a.id === t.account_id)?.name ?? ''}`}
                    {t.note !== '' && (
                      <>
                        {' · '}
                        <bdi>{amountsIn(t.note)}</bdi>
                      </>
                    )}
                  </small>
                </button>
              </li>
            ))}
          </ul>
        </details>
      ))}
    </section>
  );
}
