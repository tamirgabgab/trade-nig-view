import type { LedgerAccount } from '../api/ledger.ts';
import { ACCOUNT_KINDS } from './ledgerView.ts';
import styles from './Portfolio.module.css';

/** The account a tab is of; null: every one together. */
export function AccountSelect({
  value,
  accounts,
  onChange,
}: {
  value: number | null;
  accounts: readonly LedgerAccount[];
  onChange: (account: number | null) => void;
}) {
  return (
    <label className={styles.field}>
      Account
      <select
        value={value ?? ''}
        onChange={(e) => {
          onChange(e.target.value === '' ? null : Number(e.target.value));
        }}
      >
        <option value="">All accounts</option>
        {accounts.map((a) => (
          <option key={a.id} value={a.id}>
            {a.name} ({ACCOUNT_KINDS[a.kind]}, {a.currency})
          </option>
        ))}
      </select>
    </label>
  );
}
