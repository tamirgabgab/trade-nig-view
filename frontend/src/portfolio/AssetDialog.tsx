import { useRef, useState } from 'react';

import { useSaveAsset, type LedgerAsset, type LedgerAssetIn } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import { localToday } from '../components/lessonsView.ts';
import { ModalShell } from '../components/ModalShell.tsx';
import { AmountRows } from './AmountRows.tsx';
import { Failed } from './Failed.tsx';
import styles from './Portfolio.module.css';
import { amountsOf, ASSET_KINDS, GROUPS, rowsOf, rowsProblem } from './worthView.ts';

/** Adds something owned outside the accounts, or changes it and its values (DH4). */
export function AssetDialog({
  asset,
  onClose,
}: {
  asset: LedgerAsset | null;
  onClose: () => void;
}) {
  const [name, setName] = useState(asset?.name ?? '');
  const [kind, setKind] = useState<LedgerAssetIn['kind']>(asset?.kind ?? 'real_estate');
  const [currency, setCurrency] = useState(asset?.currency ?? 'ILS');
  const [pace, setPace] = useState(String(asset?.pace_pct ?? 0));
  const [rows, setRows] = useState(
    asset === null ? [{ day: localToday(), amount: '' }] : rowsOf(asset.values),
  );
  const save = useSaveAsset();
  const first = useRef<HTMLInputElement>(null);
  const problem = rows.length === 0 ? 'Type what it was worth on a day' : rowsProblem(rows);
  return (
    <ModalShell
      title={asset === null ? 'Add an asset' : `Edit ${asset.name}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#other-assets-and-loans"
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          const body = { name, kind, currency, pace_pct: Number(pace), values: amountsOf(rows) };
          save.mutate({ id: asset?.id ?? null, asset: body }, { onSuccess: onClose });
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
        <label className={styles.field}>
          Kind
          <select
            value={kind}
            onChange={(e) => {
              setKind(e.target.value as LedgerAssetIn['kind']);
            }}
          >
            {ASSET_KINDS.map((k) => (
              <option key={k} value={k}>
                {GROUPS[k].name}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Currency
          <select
            value={currency}
            onChange={(e) => {
              setCurrency(e.target.value as LedgerAsset['currency']);
            }}
          >
            <option value="ILS">Shekels (₪)</option>
            <option value="USD">Dollars ($)</option>
          </select>
        </label>
        <label className={styles.field}>
          Change a year between values (%)
          <input
            type="number"
            min={-99}
            max={100}
            step="any"
            required
            value={pace}
            onChange={(e) => {
              setPace(e.target.value);
            }}
          />
        </label>
        <p className={`${styles.note} ${styles.wide}`}>
          0 keeps the last value until you type the next. A car may lose 12 a year: −12. It is
          counted from its first day here; type 0 on the day you sold it.
        </p>
        <AmountRows
          label="What it was worth"
          what={`Value (${currency === 'ILS' ? '₪' : '$'})`}
          rows={rows}
          onChange={setRows}
        />
        <Failed error={save.error} wide />
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            type="submit"
            disabled={save.isPending || name.trim() === '' || problem !== null}
            title={problem ?? undefined}
          >
            Save asset
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
