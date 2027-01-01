import { Trash2 } from 'lucide-react';
import { useState } from 'react';
import { createPortal } from 'react-dom';

import { useDeleteLoan, useSaveLoan, type LedgerLoan } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import planner from '../planner/Planner.module.css';
import { MortgageOpen } from '../planner/mortgage/MortgageOpen.tsx';
import { fromLoan } from '../store/mortgageStore.ts';
import { money } from './ledgerView.ts';
import { LoanDialog } from './LoanDialog.tsx';
import styles from './Portfolio.module.css';
import { removeWithUndo } from './removeWithUndo.ts';
import { loanIn } from './worthView.ts';

const ils = (v: number | null | undefined) => money(v, 'ILS');

/** The loans beside the apartment's mortgage (DH4): what is left of each, and its next payment. */
export function Loans({ loans }: { loans: readonly LedgerLoan[] }) {
  const save = useSaveLoan();
  const remove = useDeleteLoan();
  const [open, setOpen] = useState<{ loan: LedgerLoan | null } | null>(null);
  return (
    <section className={styles.section} aria-label="Loans">
      <h2 className={styles.heading}>Loans</h2>
      {loans.length > 0 && (
        <div className={styles.preview}>
          <table className={planner.table} aria-label="Loans">
            <thead>
              <tr>
                <th scope="col">Loan</th>
                {['Left to pay', 'Next payment', 'Rate now'].map((h) => (
                  <th key={h} scope="col" className={styles.num}>
                    {h}
                  </th>
                ))}
                <th scope="col">Ends</th>
                <th scope="col">Bank’s balance of</th>
                <td />
              </tr>
            </thead>
            <tbody>
              {loans.map((n) => {
                const bank = n.balances?.at(-1);
                return (
                  <tr key={n.id}>
                    <th scope="row" dir="auto">
                      {n.name}
                    </th>
                    <td className={styles.num}>{ils(n.now)}</td>
                    <td className={styles.num}>{ils(n.payment)}</td>
                    <td className={styles.num}>{format(n.rate_now_pct, 'percent')}</td>
                    <td>{formatDay(n.ends)}</td>
                    <td>{bank === undefined ? '—' : formatDay(bank.day)}</td>
                    <td>
                      <div data-edits="" className={styles.rowActions}>
                        <MortgageOpen
                          size="sm"
                          label={`Repay ${n.name} early, or invest?`}
                          loan={fromLoan(n)}
                          from={n.name}
                        />
                        <Button
                          size="sm"
                          aria-label={`Edit ${n.name}`}
                          onClick={() => {
                            setOpen({ loan: n });
                          }}
                        >
                          Edit
                        </Button>
                        <IconButton
                          label={`Delete ${n.name}`}
                          icon={<Trash2 size={14} />}
                          onClick={() => {
                            removeWithUndo(
                              `Deleted ${n.name}`,
                              () => remove.mutateAsync(n.id),
                              () => save.mutateAsync({ id: null, loan: loanIn(n) }),
                            );
                          }}
                        />
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <div className={styles.bar}>
        <Button
          data-edits=""
          size="sm"
          onClick={() => {
            setOpen({ loan: null });
          }}
        >
          Add a loan
        </Button>
      </div>
      {open !== null &&
        createPortal(
          <LoanDialog
            loan={open.loan}
            onClose={() => {
              setOpen(null);
            }}
          />,
          document.body,
        )}
    </section>
  );
}
