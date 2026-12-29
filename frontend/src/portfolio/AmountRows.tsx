import { Plus, X } from 'lucide-react';

import { Button } from '../components/Button.tsx';
import { DateField } from '../components/DateField.tsx';
import { amountMark } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import { localToday } from '../components/lessonsView.ts';
import styles from './Portfolio.module.css';
import type { AmountRow } from './worthView.ts';

/** Amounts by day (DH4): an asset's values, or the bank's balances of a loan. */
export function AmountRows({
  label,
  what,
  rows,
  onChange,
}: {
  /** What the list is: "Values". */
  label: string;
  /** What one amount is: "Value (₪)". */
  what: string;
  rows: readonly AmountRow[];
  onChange: (rows: AmountRow[]) => void;
}) {
  const change = (index: number, part: Partial<AmountRow>) => {
    onChange(rows.map((r, i) => (i === index ? { ...r, ...part } : r)));
  };
  return (
    <div role="group" aria-label={label} className={styles.wide}>
      <span className={styles.note}>{label}</span>
      {rows.map((row, i) => (
        <div key={i} className={styles.amountRow}>
          <DateField
            label={`Day of row ${String(i + 1)}`}
            value={row.day}
            max={localToday()}
            onChange={(day) => {
              change(i, { day });
            }}
          />
          <input
            type="number"
            min={0}
            step="any"
            required
            aria-label={`${what}, row ${String(i + 1)}`}
            data-amount={amountMark(row.amount)}
            value={row.amount}
            onChange={(e) => {
              change(i, { amount: e.target.value });
            }}
          />
          <IconButton
            label={`Remove row ${String(i + 1)}`}
            icon={<X size={14} />}
            onClick={() => {
              onChange(rows.filter((_, k) => k !== i));
            }}
          />
        </div>
      ))}
      <Button
        size="sm"
        onClick={() => {
          onChange([{ day: localToday(), amount: '' }, ...rows]);
        }}
      >
        <Plus size={14} /> Add a day
      </Button>
    </div>
  );
}
