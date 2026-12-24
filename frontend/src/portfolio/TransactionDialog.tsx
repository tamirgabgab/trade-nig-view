import { useRef, useState } from 'react';

import {
  useAddTrade,
  useAddTransaction,
  useLedgerTheses,
  useRuleCheck,
  type LedgerAccount,
  type LedgerCurrency,
  type LedgerKind,
} from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { localToday } from '../components/lessonsView.ts';
import confirm from '../components/ConfirmDialog.module.css';
import shell from '../components/ModalShell.module.css';
import { useDebounced } from '../components/lab/useDebounced.ts';
import { ModalShell } from '../components/ModalShell.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import {
  CURRENCIES,
  KIND_LABELS,
  KINDS,
  kindFields,
  transactionBody,
  type FormText,
} from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { thesisOf } from './rulesView.ts';
import { TradeWords, type Words } from './TradeWords.tsx';

/** What a new transaction starts from (a split proposal fills it). */
export interface TransactionSeed {
  account_id: number;
  kind?: LedgerKind;
  symbol?: string;
  day?: string;
  ratio?: number;
  currency?: LedgerCurrency;
}

/** The ledger holds no earlier day; a year half typed (0202) is not sent. */
const FIRST_DAY = '1900-01-01';

/** Add a transaction by hand; the server refuses what the ledger cannot hold (an oversell). A buy
 *  or a sale is saved with what the user says of it, if anything (RM9). */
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
  const [words, setWords] = useState<Words>({
    thesis: { why: '', sell_when: '', review: '' },
    reason: '',
    as_written: null,
  });
  const [stopped, setStopped] = useState(false);
  const plain = useAddTransaction();
  const withWords = useAddTrade();
  const add = withWords.isIdle ? plain : withWords;
  const theses = useLedgerTheses(useSettingsStore((s) => s.portfolio.thesis_months)).data;
  const body = transactionBody(account, kind, day, currency, text, note);
  // A Model portfolio's trades have no thesis and keep no rule.
  const trade =
    (kind === 'buy' || kind === 'sell') &&
    body.symbol != null &&
    accounts.find((a) => a.id === account)?.kind !== 'model';
  const versions = trade ? thesisOf(theses, text.symbol) : [];
  const offered = trade && kind === 'buy' && versions.length === 0 ? theses : undefined;
  // A sale of the past is asked by what was written by its day, as Decisions counts it.
  const then = kind === 'sell' ? versions.find((v) => v.written <= day) : undefined;
  const sellWhen = then?.sell_when || undefined;
  const why = offered === undefined ? '' : words.thesis.why.trim();
  // A thesis has a why: what would make them sell is not dropped with no word.
  const half = offered !== undefined && why === '' && words.thesis.sell_when.trim() !== '';
  const complete =
    trade && day !== '' && (body.units ?? 0) > 0 && (body.price ?? body.amount ?? 0) > 0;
  const broken = useRuleCheck(
    useDebounced(complete && !add.isPending ? { ...body, note: '' } : null),
    why !== '',
  );
  const save = () => {
    if (half) {
      setStopped(true);
      return;
    }
    const said = {
      thesis: why === '' ? null : words.thesis,
      reason: broken.length > 0 ? words.reason.trim() : '',
      as_written: sellWhen === undefined ? null : words.as_written,
    };
    if (said.thesis === null && said.reason === '' && said.as_written === null) {
      withWords.reset();
      plain.mutate(body, { onSuccess: onClose });
    } else {
      withWords.mutate({ transaction: body, ...said }, { onSuccess: onClose });
    }
  };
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
          save();
        }}
      >
        <label className={styles.field}>
          Account
          <select
            className={shell.input}
            value={account}
            onChange={(e) => {
              const id = Number(e.target.value);
              setAccount(id);
              const of = accounts.find((a) => a.id === id);
              if (of !== undefined) setCurrency(of.currency);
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
            min={FIRST_DAY}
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
        <TradeWords
          symbol={text.symbol.trim().toUpperCase()}
          offer={offered}
          sellWhen={sellWhen}
          broken={broken}
          words={words}
          onChange={setWords}
        />
        {stopped && half && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            Type why you buy it too, or clear what would make you sell.
          </p>
        )}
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
