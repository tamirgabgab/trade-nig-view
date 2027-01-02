import { Trash2 } from 'lucide-react';
import { useState } from 'react';
import { createPortal } from 'react-dom';

import { useAddAwards, useDeleteAward, type LedgerAward } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { IconButton } from '../components/IconButton.tsx';
import planner from '../planner/Planner.module.css';
import { AwardDialog } from './AwardDialog.tsx';
import { ExportButtons } from './ExportButtons.tsx';
import { FillAwardsDialog } from './FillAwardsDialog.tsx';
import { awardsTable } from './ledgerTables.ts';
import { SHARES_ID, awardIn, awardName, money, unitsText } from './ledgerView.ts';
import { Failed } from './Failed.tsx';
import { Warnings } from './Warnings.tsx';
import styles from './Portfolio.module.css';
import { removeWithUndo } from './removeWithUndo.ts';
import { useEmployer } from './useEmployer.ts';

const ils = (v: number | null | undefined) => money(v, 'ILS');

/**
 * The shares the employer gave or sold (RM10, ADR 0244), with the trustee and in no account of the
 * ledger: what vested, what did not, and what selling the vested ones today would leave.
 */
export function EmployerShares() {
  const { data, error } = useEmployer();
  const add = useAddAwards();
  const remove = useDeleteAward();
  const [open, setOpen] = useState<'fill' | { award: LedgerAward | null } | null>(null);
  const close = () => {
    setOpen(null);
  };
  const removeAward = (a: LedgerAward) => {
    removeWithUndo(
      `Deleted ${awardName(a)}`,
      () => remove.mutateAsync(a.id),
      () => add.mutateAsync([awardIn(a)]),
    );
  };
  return (
    <section id={SHARES_ID} className={styles.section} aria-label="Employer’s shares">
      <div className={styles.headingRow}>
        <h2 className={styles.heading}>Employer’s shares</h2>
        <div className={styles.headingTools}>
          {data !== undefined && data.awards.length > 0 && (
            <ExportButtons
              name="Employer’s shares"
              file={['employer-shares']}
              table={() => awardsTable(data.awards)}
            />
          )}
        </div>
      </div>
      <p className={styles.note}>
        RSU grants and ESPP purchases held with the trustee: in no account above, so nothing is
        counted twice. What has not vested is lost if you leave, and is in no total. Claude does not
        read them.
      </p>
      <Failed error={error} />
      {(data?.awards ?? []).length > 0 && data !== undefined && (
        <>
          <Warnings of={data.warnings} />
          <div className={styles.preview}>
            <table className={planner.table} aria-label="Employer’s shares">
              <thead>
                <tr>
                  <th scope="col">Shares</th>
                  <th scope="col">Given or bought</th>
                  {['Units', 'Sold', 'Held', 'Value', 'Not vested', 'Its value'].map((h) => (
                    <th key={h} scope="col" className={styles.num}>
                      {h}
                    </th>
                  ))}
                  <th scope="col">Next vest</th>
                  <th scope="col">24 months end</th>
                  <td />
                </tr>
              </thead>
              <tbody>
                {data.awards.map((a) => (
                  <tr key={a.id}>
                    <th scope="row">
                      {a.symbol} {a.kind.toUpperCase()}
                    </th>
                    <td>{formatDay(a.day)}</td>
                    <td className={styles.num}>{unitsText(a.units)}</td>
                    <td className={styles.num}>{unitsText(a.sold)}</td>
                    <td className={styles.num}>{unitsText(a.held)}</td>
                    <td className={styles.num}>{ils(a.value)}</td>
                    <td className={styles.num}>{unitsText(a.unvested)}</td>
                    <td className={styles.num}>{ils(a.unvested_value)}</td>
                    <td>
                      {a.next_vest === null
                        ? '—'
                        : `${unitsText(a.next_vest.units)} on ${formatDay(a.next_vest.day)}`}
                    </td>
                    <td>{formatDay(a.capital_from)}</td>
                    <td>
                      <div data-edits="" className={styles.rowActions}>
                        <Button
                          size="sm"
                          aria-label={`Edit ${awardName(a)}`}
                          onClick={() => {
                            setOpen({ award: a });
                          }}
                        >
                          Edit
                        </Button>
                        <IconButton
                          label={`Delete ${awardName(a)}`}
                          icon={<Trash2 size={14} />}
                          onClick={() => {
                            removeAward(a);
                          }}
                        />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            Held: {ils(data.value)}. Sold today: tax of {ils(data.tax)}, {ils(data.after_tax)} left.
            Not vested: {ils(data.unvested_value)}.
          </p>
          <p className={styles.note}>
            Of a sale today {ils(data.work)} would be work income and{' '}
            {data.capital < 0
              ? `${ils(-data.capital)} a capital loss, which saves no tax here`
              : `${ils(data.capital)} a capital gain`}
            , by section 102 as Settings › Equity has it.{' '}
            {data.income_known
              ? 'The tax is what it adds to the yearly income of Settings › Tax and to selling the whole portfolio in the same year.'
              : 'No yearly income is typed in Settings › Tax, so the work income is taxed at the top rate, with no surtax.'}{' '}
            An estimate, not tax advice.
          </p>
        </>
      )}
      <div data-edits="" className={styles.bar}>
        <Button
          size="sm"
          onClick={() => {
            setOpen({ award: null });
          }}
        >
          Add a grant or a purchase
        </Button>
        <Button
          size="sm"
          onClick={() => {
            setOpen('fill');
          }}
        >
          Fill from the Equity tab
        </Button>
      </div>
      {open !== null &&
        createPortal(
          open === 'fill' ? (
            <FillAwardsDialog onClose={close} />
          ) : (
            <AwardDialog award={open.award} onClose={close} />
          ),
          document.body,
        )}
    </section>
  );
}
