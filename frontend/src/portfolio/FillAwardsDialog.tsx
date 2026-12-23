import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useAddAwards, useProposedAwards } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import confirm from '../components/ConfirmDialog.module.css';
import { format } from '../components/formatNumber.ts';
import { ModalShell } from '../components/ModalShell.tsx';
import { plansRequest } from '../planner/equityPlan.ts';
import planner from '../planner/Planner.module.css';
import { useEquityStore } from '../store/equityStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { awardName, unitsText } from './ledgerView.ts';
import styles from './Portfolio.module.css';

/** The grants and purchases the Planner's Equity tab had by today, to choose from (RM10): nothing
 *  is written before the button. */
export function FillAwardsDialog({ onClose }: { onClose: () => void }) {
  const equity = useEquityStore();
  const cpi = useSettingsStore((s) => s.equity.assumed_cpi_pct);
  const form = plansRequest(equity, new Date().getFullYear(), cpi);
  const { data, error } = useProposedAwards(form);
  const add = useAddAwards();
  const [left, setLeft] = useState<ReadonlySet<string>>(new Set());
  const awards = data?.awards ?? [];
  const chosen = awards.filter((a) => !left.has(awardName(a)));
  return (
    <ModalShell
      title="Fill from the Equity tab"
      onClose={onClose}
      guide="guide-portfolio#shares-from-your-employer"
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          add.mutate(chosen, { onSuccess: onClose });
        }}
      >
        <p className={`${styles.note} ${styles.wide}`}>
          What the Planner’s Equity form would have given by today, at the prices of then: check it
          against the trustee’s statement. Nothing is taken as sold. Edit corrects a row once it is
          added.
        </p>
        {typeof form === 'string' && (
          <p className={`${styles.warning} ${styles.wide}`}>In the Equity tab: {form}</p>
        )}
        {(data?.warnings ?? []).map((w) => (
          <p key={w} className={`${styles.warning} ${styles.wide}`}>
            {w}
          </p>
        ))}
        {data !== undefined && awards.length === 0 && (
          <p className={`${styles.note} ${styles.wide}`}>Nothing to add.</p>
        )}
        {awards.length > 0 && (
          <div className={`${styles.preview} ${styles.wide}`}>
            <table className={planner.table} aria-label="Proposed shares">
              <thead>
                <tr>
                  <th scope="col">Add</th>
                  <th scope="col">Day</th>
                  <th scope="col" className={styles.num}>
                    Units
                  </th>
                  <th scope="col" className={styles.num}>
                    Price paid
                  </th>
                </tr>
              </thead>
              <tbody>
                {awards.map((a) => {
                  const name = awardName(a);
                  return (
                    <tr key={name}>
                      <th scope="row">
                        <label className={styles.rule}>
                          <input
                            type="checkbox"
                            aria-label={name}
                            checked={!left.has(name)}
                            onChange={(e) => {
                              const next = new Set(left);
                              if (e.target.checked) next.delete(name);
                              else next.add(name);
                              setLeft(next);
                            }}
                          />
                          {a.symbol} {a.kind.toUpperCase()}
                        </label>
                      </th>
                      <td>{formatDay(a.day)}</td>
                      <td className={styles.num}>{unitsText(a.units)}</td>
                      <td className={styles.num}>
                        {a.kind === 'espp' ? format(a.price, 'price') : '—'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        {(error ?? add.error) !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {errorText(error ?? add.error)}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={add.isPending || chosen.length === 0}>
            Add {format(chosen.length, 'count')}
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
