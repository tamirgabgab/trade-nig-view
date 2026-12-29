import { useRef, useState } from 'react';

import { useSaveMortgage, type LedgerDayAmount, type LedgerNetWorth } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import confirm from '../components/ConfirmDialog.module.css';
import { format } from '../components/formatNumber.ts';
import { ModalShell } from '../components/ModalShell.tsx';
import { AmountRows } from './AmountRows.tsx';
import { Failed } from './Failed.tsx';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { amountsOf, rowsOf, rowsProblem } from './worthView.ts';

/** The bank's balances of the mortgage of the Planner's apartment (DH4): each takes the place of
 *  the computed one from its day on. */
export function MortgageDialog({
  apartment,
  name,
  mortgage,
  balances,
  onClose,
}: {
  /** Net worth's choice, which the balances belong to, and what it is called. */
  apartment: string;
  name: string;
  mortgage: NonNullable<LedgerNetWorth['apartment']>;
  balances: readonly LedgerDayAmount[];
  onClose: () => void;
}) {
  const [rows, setRows] = useState(rowsOf(balances));
  const save = useSaveMortgage();
  const cancel = useRef<HTMLButtonElement>(null);
  const problem = rowsProblem(rows, mortgage.bought);
  return (
    <ModalShell
      title={`Mortgage balance: ${name}`}
      onClose={onClose}
      initialFocus={cancel}
      guide="guide-portfolio#other-assets-and-loans"
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          const { bought: day, loan: amount } = mortgage;
          const body = { apartment, day, amount, balances: amountsOf(rows) };
          save.mutate(body, { onSuccess: onClose });
        }}
      >
        <p className={`${styles.note} ${styles.wide}`}>
          The Planner computes {money(mortgage.computed, 'ILS')} for today. A balance from the bank
          takes its place from that day, and the payments go on from it. It belongs to this mortgage
          alone, of {money(mortgage.loan, 'ILS')} from {formatDay(mortgage.bought)}.
        </p>
        {mortgage.tracks > 1 && (
          <p className={`${styles.note} ${styles.wide}`}>
            This mortgage has {format(mortgage.tracks, 'count')} tracks, and a typed balance is
            shared between them as they were. After repaying one of them early this is rough: type
            the balance again now and then.
          </p>
        )}
        <AmountRows
          label="Balances from the bank"
          what="Balance (₪)"
          rows={rows}
          onChange={setRows}
        />
        <Failed error={save.error} wide />
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button ref={cancel} onClick={onClose}>
            Cancel
          </Button>
          <Button
            variant="primary"
            type="submit"
            disabled={save.isPending || problem !== null}
            title={problem ?? undefined}
          >
            Save balances
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
