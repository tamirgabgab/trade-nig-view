import { useRef, useState } from 'react';

import { useAddAccount, type LedgerAccount, type LedgerCurrency } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import { ACCOUNT_KINDS, CURRENCIES } from './ledgerView.ts';
import styles from './Portfolio.module.css';

/** A new account of the ledger: its name, its kind and the currency it is shown in. */
export function AccountDialog({ onClose }: { onClose: (made?: LedgerAccount) => void }) {
  const [name, setName] = useState('');
  const [kind, setKind] = useState<LedgerAccount['kind']>('brokerage');
  const [currency, setCurrency] = useState<LedgerCurrency>('ILS');
  const add = useAddAccount();
  const ref = useRef<HTMLInputElement>(null);
  return (
    <ModalShell
      title="Add account"
      onClose={() => {
        onClose();
      }}
      initialFocus={ref}
      guide="guide-portfolio#accounts"
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          add.mutate(
            { name: name.trim(), kind, currency },
            {
              onSuccess: (made) => {
                onClose(made);
              },
            },
          );
        }}
      >
        <label className={`${styles.field} ${styles.wide}`}>
          Name
          <input
            ref={ref}
            className={shell.input}
            dir="auto"
            value={name}
            maxLength={60}
            required
            onChange={(e) => {
              setName(e.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          Kind
          <select
            className={shell.input}
            value={kind}
            onChange={(e) => {
              setKind(e.target.value as LedgerAccount['kind']);
            }}
          >
            {Object.entries(ACCOUNT_KINDS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Shown in
          <select
            className={shell.input}
            value={currency}
            onChange={(e) => {
              setCurrency(e.target.value as LedgerCurrency);
            }}
          >
            {CURRENCIES.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </label>
        {add.error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {add.error.message}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button
            onClick={() => {
              onClose();
            }}
          >
            Cancel
          </Button>
          <Button variant="primary" type="submit" disabled={add.isPending || name.trim() === ''}>
            Add account
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
