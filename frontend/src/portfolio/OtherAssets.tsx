import { Trash2 } from 'lucide-react';
import { useState } from 'react';
import { createPortal } from 'react-dom';

import { useDeleteAsset, useSaveAsset, type LedgerAsset } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import planner from '../planner/Planner.module.css';
import { AssetDialog } from './AssetDialog.tsx';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { removeWithUndo } from './removeWithUndo.ts';
import { assetIn, GROUPS } from './worthView.ts';

/** What is owned outside the accounts (DH4), each with its newest typed value. */
export function OtherAssets({ assets }: { assets: readonly LedgerAsset[] }) {
  const save = useSaveAsset();
  const remove = useDeleteAsset();
  const [open, setOpen] = useState<{ asset: LedgerAsset | null } | null>(null);
  return (
    <section className={styles.section} aria-label="Other assets">
      <h2 className={styles.heading}>Other assets</h2>
      <p className={styles.note}>
        What you own outside the accounts, by the values you type: an apartment, a car, money you
        lent. Claude does not read them, nor the loans.
      </p>
      {assets.length > 0 && (
        <div className={styles.preview}>
          <table className={planner.table} aria-label="Other assets">
            <thead>
              <tr>
                <th scope="col">Asset</th>
                <th scope="col">Kind</th>
                <th scope="col" className={styles.num}>
                  Value today
                </th>
                <th scope="col" className={styles.num}>
                  Last typed
                </th>
                <th scope="col">On</th>
                <th scope="col" className={styles.num}>
                  Change a year
                </th>
                <td />
              </tr>
            </thead>
            <tbody>
              {assets.map((a) => {
                const last = a.values.at(-1);
                return (
                  <tr key={a.id}>
                    <th scope="row" dir="auto">
                      {a.name}
                    </th>
                    <td>{GROUPS[a.kind].name}</td>
                    <td className={styles.num}>{money(a.now, 'ILS')}</td>
                    <td className={styles.num}>{money(last?.amount, a.currency)}</td>
                    <td>{formatDay(last?.day ?? '')}</td>
                    <td className={styles.num}>
                      {a.pace_pct ? format(a.pace_pct, 'percent', { signed: true }) : '—'}
                    </td>
                    <td>
                      <div data-edits="" className={styles.rowActions}>
                        <Button
                          size="sm"
                          aria-label={`Edit ${a.name}`}
                          onClick={() => {
                            setOpen({ asset: a });
                          }}
                        >
                          Edit
                        </Button>
                        <IconButton
                          label={`Delete ${a.name}`}
                          icon={<Trash2 size={14} />}
                          onClick={() => {
                            removeWithUndo(
                              `Deleted ${a.name}`,
                              () => remove.mutateAsync(a.id),
                              () => save.mutateAsync({ id: null, asset: assetIn(a) }),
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
            setOpen({ asset: null });
          }}
        >
          Add an asset
        </Button>
      </div>
      {open !== null &&
        createPortal(
          <AssetDialog
            asset={open.asset}
            onClose={() => {
              setOpen(null);
            }}
          />,
          document.body,
        )}
    </section>
  );
}
