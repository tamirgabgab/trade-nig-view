import { useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  transactionIn,
  useAddTrade,
  useAddTransaction,
  useChangeTransaction,
  useLedgerAnswers,
  useLedgerTheses,
  useRuleCheck,
  type LedgerAccount,
  type LedgerCurrency,
  type LedgerKind,
  type LedgerTransaction,
  type LedgerWords,
} from '../api/ledger.ts';
import { DateField } from '../components/DateField.tsx';
import { Button } from '../components/Button.tsx';
import { localToday } from '../components/lessonsView.ts';
import confirm from '../components/ConfirmDialog.module.css';
import { amountMark } from '../components/formatNumber.ts';
import { useDebounced } from '../components/lab/useDebounced.ts';
import { ModalShell } from '../components/ModalShell.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  CURRENCIES,
  formText,
  KIND_LABELS,
  KINDS,
  kindFields,
  transactionBody,
  transactionName,
  type FormText,
} from './ledgerView.ts';
import { Failed } from './Failed.tsx';
import styles from './Portfolio.module.css';
import { thesisOf } from './rulesView.ts';
import { TradeWords, type Words } from './TradeWords.tsx';

/** What the form starts from: a split proposal fills some of it, a saved transaction all. */
export type TransactionSeed = Pick<LedgerTransaction, 'account_id'> & Partial<LedgerTransaction>;

const UNSAID: Words = {
  thesis: { why: '', sell_when: '', review: '' },
  reason: '',
  as_written: null,
};

/** The ledger holds no earlier day; a year half typed (0202) is not sent. */
const FIRST_DAY = '1900-01-01';

/** Add a transaction by hand, or change a saved one in its place, with an Undo (UI2); the server
 *  refuses what the ledger cannot hold (an oversell). A buy or a sale is saved with what the user
 *  says of it, if anything (RM9). */
export function TransactionDialog({
  accounts,
  seed,
  edit,
  onClose,
}: {
  accounts: LedgerAccount[];
  seed: TransactionSeed;
  /** The saved one to change, which is the seed too. */
  edit?: LedgerTransaction | undefined;
  onClose: () => void;
}) {
  const [account, setAccount] = useState(seed.account_id);
  const [kind, setKind] = useState<LedgerKind>(seed.kind ?? 'buy');
  const [day, setDay] = useState(seed.day ?? localToday());
  const [currency, setCurrency] = useState<LedgerCurrency>(
    seed.currency ?? accounts.find((a) => a.id === seed.account_id)?.currency ?? 'ILS',
  );
  const [note, setNote] = useState(seed.note ?? '');
  const [text, setText] = useState<FormText>(() => formText(seed));
  // What was said of the trade it is, until something else is typed.
  const was =
    useLedgerAnswers(edit !== undefined).data?.find(
      (a) =>
        a.account_id === edit?.account_id &&
        a.day === edit.day &&
        a.symbol === edit.symbol &&
        a.side === edit.kind,
    ) ?? UNSAID;
  const [typed, setWords] = useState<Words | null>(null);
  const words = typed ?? { ...UNSAID, reason: was.reason, as_written: was.as_written };
  const [stopped, setStopped] = useState(false);
  const plain = useAddTransaction();
  const withWords = useAddTrade();
  const change = useChangeTransaction();
  const add = edit !== undefined ? change : withWords.isIdle ? plain : withWords;
  const theses = useLedgerTheses(useSettingsStore((s) => s.portfolio.thesis_months)).data;
  const body = {
    ...transactionBody(account, kind, day, currency, text, note),
    value_date: edit?.value_date ?? null,
  };
  // A Model portfolio's trades have no thesis and keep no rule.
  const trade =
    (kind === 'buy' || kind === 'sell') &&
    body.symbol != null &&
    accounts.find((a) => a.id === account)?.kind !== 'model';
  const versions = trade ? thesisOf(theses, text.symbol) : [];
  const offered =
    edit === undefined && trade && kind === 'buy' && versions.length === 0 ? theses : undefined;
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
    edit?.id,
  );
  const saveChange = (before: LedgerTransaction) => {
    const reason = words.reason.trim();
    // Only what was said anew: the rest goes with the trade as it is.
    const said: LedgerWords = {
      ...(broken.length > 0 && reason !== was.reason && { reason }),
      ...(sellWhen !== undefined &&
        words.as_written !== was.as_written && { as_written: words.as_written }),
    };
    const undo = {
      id: before.id,
      transaction: transactionIn(before),
      said: {
        ...('reason' in said && { reason: was.reason }),
        ...('as_written' in said && { as_written: was.as_written }),
      },
    };
    change.mutate(
      { id: before.id, transaction: body, said },
      {
        onSuccess: () => {
          const { showToast, showError } = useUiStore.getState();
          onClose();
          showToast(`Changed the ${transactionName(before)}`, () => {
            change.mutateAsync(undo).catch((e: unknown) => {
              showError(errorText(e));
            });
          });
        },
      },
    );
  };
  const save = () => {
    if (edit !== undefined) {
      saveChange(edit);
      return;
    }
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
        type={numeric ? 'number' : 'text'}
        step="any"
        dir="auto"
        data-amount={
          numeric && key !== 'price' && key !== 'ratio' ? amountMark(text[key]) : undefined
        }
        value={text[key]}
        onChange={(e) => {
          // A trade has a price or a total: the total typed before would win over the new price.
          const other = { price: 'amount', amount: 'price' }[key as string];
          setText({
            ...text,
            ...(show.price && other !== undefined && { [other]: '' }),
            [key]: e.target.value,
          });
        }}
      />
    </label>
  );
  return (
    <ModalShell
      title={edit === undefined ? 'Add transaction' : 'Edit transaction'}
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
            value={account}
            onChange={(e) => {
              const id = Number(e.target.value);
              setAccount(id);
              const of = accounts.find((a) => a.id === id);
              // A saved one keeps the currency it was made in.
              if (of !== undefined && edit === undefined) setCurrency(of.currency);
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
        <div className={styles.field}>
          <span>Trade date</span>
          <DateField label="Trade date" value={day} min={FIRST_DAY} onChange={setDay} />
        </div>
        <label className={styles.field}>
          {show.conversion ? 'From currency' : 'Currency'}
          <select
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
        <Failed error={add.error} wide />
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={add.isPending}>
            {edit === undefined ? 'Add transaction' : 'Save changes'}
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
