import { useRef, useState } from 'react';

import {
  useAddTransaction,
  type LedgerAccount,
  type LedgerCurrency,
  type LedgerKind,
} from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { localToday } from '../components/lessonsView.ts';
import confirm from '../components/ConfirmDialog.module.css';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import {
  CURRENCIES,
  KIND_LABELS,
  KINDS,
  kindFields,
  transactionBody,
  type FormText,
} from './ledgerView.ts';
import styles from './Portfolio.module.css';

/** What a new transaction starts from (a split proposal fills it). */
export interface TransactionSeed {
  account_id: number;
  kind?: LedgerKind;
  symbol?: string;
  day?: string;
  ratio?: number;
  currency?: LedgerCurrency;
}

/** Add a transaction by hand; the server refuses what the ledger cannot hold (an oversell). */
export function TransactionDialog({
  accounts,
  seed,
  onClose,
}: {
  accounts: LedgerAccount[];
  seed: TransactionSeed;
  onClose: () => void;
}) {
  const [account, setAccount] = useState(seed.account_id);
  const [kind, setKind] = useState<LedgerKind>(seed.kind ?? 'buy');
  const [day, setDay] = useState(seed.day ?? localToday());
  const [currency, setCurrency] = useState<LedgerCurrency>(
    seed.currency ?? accounts.find((a) => a.id === seed.account_id)?.currency ?? 'ILS',
  );
  const [note, setNote] = useState('');
  const [text, setText] = useState<FormText>({
    symbol: seed.symbol ?? '',
    units: '',
    price: '',
    amount: '',
    fee: '',
    tax: '',
    ratio: seed.ratio === undefined ? '' : String(seed.ratio),
    to_amount: '',
  });
  const add = useAddTransaction();
  const ref = useRef<HTMLSelectElement>(null);
  const show = kindFields(kind);
  const input = (key: keyof FormText, label: string, numeric = true) => (
    <label className={styles.field}>
      {label}
      <input
        className={shell.input}
        type={numeric ? 'number' : 'text'}
        step="any"
        dir="auto"
        value={text[key]}
        onChange={(e) => {
          setText({ ...text, [key]: e.target.value });
        }}
      />
    </label>
  );
  return (
    <ModalShell
      title="Add transaction"
      onClose={onClose}
      initialFocus={ref}
      className={styles.dialog}
      guide="guide-portfolio#transactions"
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          add.mutate(transactionBody(account, kind, day, currency, text, note), {
            onSuccess: onClose,
          });
        }}
      >
        <label className={styles.field}>
          Account
          <select
            className={shell.input}
            value={account}
            onChange={(e) => {
              setAccount(Number(e.target.value));
            }}
          >
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Kind
          <select
            ref={ref}
            className={shell.input}
            value={kind}
            onChange={(e) => {
              setKind(e.target.value as LedgerKind);
            }}
          >
            {KINDS.map((k) => (
              <option key={k} value={k}>
                {KIND_LABELS[k]}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Trade date
          <input
            className={shell.input}
            type="date"
            value={day}
            required
            onChange={(e) => {
              setDay(e.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          {show.conversion ? 'From currency' : 'Currency'}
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
        {show.symbol && input('symbol', 'Symbol', false)}
        {show.units && input('units', 'Units')}
        {show.price && input('price', 'Price per unit')}
        {show.amount !== null && input('amount', show.amount)}
        {show.fee && input('fee', 'Commission')}
        {show.tax && input('tax', 'Tax withheld')}
        {show.ratio && input('ratio', 'New units per old unit')}
        {show.conversion &&
          input('to_amount', `Amount received in ${currency === 'ILS' ? 'USD' : 'ILS'}`)}
        <label className={`${styles.field} ${styles.wide}`}>
          Note
          <input
            className={shell.input}
            dir="auto"
            maxLength={500}
            value={note}
            onChange={(e) => {
              setNote(e.target.value);
            }}
          />
        </label>
        {add.error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {add.error.message}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={add.isPending}>
            Add transaction
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
