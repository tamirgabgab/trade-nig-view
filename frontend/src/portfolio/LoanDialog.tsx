import { useRef, useState } from 'react';

import { useSaveLoan, type LedgerLoan, type LedgerLoanIn } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import { DateField } from '../components/DateField.tsx';
import panel from '../components/ForecastPanel.module.css';
import { amountMark } from '../components/formatNumber.ts';
import { localToday } from '../components/lessonsView.ts';
import { ModalShell } from '../components/ModalShell.tsx';
import { AmountRows } from './AmountRows.tsx';
import { Failed } from './Failed.tsx';
import styles from './Portfolio.module.css';
import { amountsOf, rowsOf, rowsProblem } from './worthView.ts';

type RateKind = NonNullable<LedgerLoanIn['rate_kind']>;
type Repayment = NonNullable<LedgerLoanIn['repayment']>;
/** What each kind of rate is called, and what its number is. */
const RATES: Record<RateKind, readonly [string, string]> = {
  fixed: ['Fixed', 'Rate a year (%)'],
  prime: ['Prime', 'Above prime (%), or below it with a minus'],
  variable: ['Variable', 'First rate a year (%)'],
};
const REPAYMENTS: Record<Repayment, string> = {
  spitzer: 'Spitzer (equal payments)',
  equal_principal: 'Equal principal',
  balloon: 'Balloon (all at the end)',
};

/** Adds a loan with its terms, or changes it and the bank's balances of it (DH4). */
export function LoanDialog({ loan, onClose }: { loan: LedgerLoan | null; onClose: () => void }) {
  const [name, setName] = useState(loan?.name ?? '');
  const [day, setDay] = useState(loan?.day ?? localToday());
  const [amount, setAmount] = useState(loan === null ? '' : String(loan.amount));
  const [months, setMonths] = useState(loan === null ? '' : String(loan.months));
  const [kind, setKind] = useState<RateKind>(loan?.rate_kind ?? 'fixed');
  const [rate, setRate] = useState(loan === null ? '' : String(loan.rate_pct));
  const [reset, setReset] = useState(String(loan?.reset_years ?? 5));
  const [linked, setLinked] = useState(loan?.linked ?? false);
  const [repayment, setRepayment] = useState<Repayment>(loan?.repayment ?? 'spitzer');
  const [rows, setRows] = useState(rowsOf(loan?.balances ?? []));
  const save = useSaveLoan();
  const first = useRef<HTMLInputElement>(null);
  const problem = rowsProblem(rows, day);
  return (
    <ModalShell
      title={loan === null ? 'Add a loan' : `Edit ${loan.name}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#other-assets-and-loans"
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          const body = {
            name,
            day,
            amount: Number(amount),
            months: Number(months),
            rate_kind: kind,
            rate_pct: Number(rate),
            linked,
            // Not on screen for the other rates, so never why a loan is refused.
            reset_years: kind === 'variable' ? Number(reset) : 5,
            repayment,
            balances: amountsOf(rows),
          };
          save.mutate({ id: loan?.id ?? null, loan: body }, { onSuccess: onClose });
        }}
      >
        <label className={styles.field}>
          Name
          <input
            ref={first}
            value={name}
            maxLength={60}
            required
            onChange={(e) => {
              setName(e.target.value);
            }}
          />
        </label>
        <div className={styles.field}>
          <span>Taken on</span>
          <DateField label="Taken on" value={day} max={localToday()} onChange={setDay} />
        </div>
        <label className={styles.field}>
          Amount (₪)
          <input
            type="number"
            min={0}
            step="any"
            required
            data-amount={amountMark(amount)}
            value={amount}
            onChange={(e) => {
              setAmount(e.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          Months
          <input
            type="number"
            min={1}
            max={480}
            required
            value={months}
            onChange={(e) => {
              setMonths(e.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          Rate
          <select
            value={kind}
            onChange={(e) => {
              setKind(e.target.value as RateKind);
            }}
          >
            {Object.entries(RATES).map(([k, [text]]) => (
              <option key={k} value={k}>
                {text}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          {RATES[kind][1]}
          <input
            type="number"
            min={-5}
            max={30}
            step="any"
            required
            value={rate}
            onChange={(e) => {
              setRate(e.target.value);
            }}
          />
        </label>
        {kind === 'variable' && (
          <label className={styles.field}>
            Rate set again every (years)
            <input
              type="number"
              min={1}
              max={10}
              required
              value={reset}
              onChange={(e) => {
                setReset(e.target.value);
              }}
            />
          </label>
        )}
        <label className={styles.field}>
          Repayment
          <select
            value={repayment}
            onChange={(e) => {
              setRepayment(e.target.value as Repayment);
            }}
          >
            {Object.entries(REPAYMENTS).map(([k, text]) => (
              <option key={k} value={k}>
                {text}
              </option>
            ))}
          </select>
        </label>
        <label className={`${panel.check} ${styles.wide}`}>
          <input
            type="checkbox"
            checked={linked}
            onChange={(e) => {
              setLinked(e.target.checked);
            }}
          />
          The balance follows the CPI
        </label>
        <p className={`${styles.note} ${styles.wide}`}>
          The balance is computed each month. A balance from the bank takes its place from that day,
          and the payments go on from it. Type 0 on the day you repaid it all.
        </p>
        <AmountRows
          label="Balances from the bank"
          what="Balance (₪)"
          rows={rows}
          onChange={setRows}
        />
        <Failed error={save.error} wide />
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            type="submit"
            disabled={
              save.isPending ||
              name.trim() === '' ||
              day === '' ||
              !(Number(amount) > 0) ||
              !(Number(months) >= 1) ||
              rate.trim() === '' ||
              problem !== null
            }
            title={problem ?? undefined}
          >
            Save loan
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
