import { Plus } from 'lucide-react';
import { useRef, useState } from 'react';

import { useSaveTargets, type LedgerDimension, type LedgerGroup } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import { format } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import planner from '../planner/Planner.module.css';
import styles from './Portfolio.module.css';

/** Two hundredths of a percent: the backend's tolerance on 100%. */
const TOLERANCE = 0.01;

/** The first values: the saved targets, else today's weights (rounded), so 100% is near. */
function seed(groups: readonly LedgerGroup[], saved: Record<string, number> | undefined) {
  const names = [...new Set([...groups.map((g) => g.name), ...Object.keys(saved ?? {})])];
  return Object.fromEntries(
    names.map((name) => {
      const weight = groups.find((g) => g.name === name)?.weight ?? 0;
      const value = saved === undefined ? Math.round(weight * 10_000) / 100 : (saved[name] ?? 0);
      return [name, String(value)];
    }),
  );
}

/**
 * A dimension's target weights (XY14, ADR 0193): a percent for each group held (and any added),
 * saved only when they add up to 100. A held group left at 0 is to be sold or not bought.
 */
export function TargetsDialog({
  dimension,
  label,
  groups,
  saved,
  onClose,
}: {
  dimension: LedgerDimension;
  label: string;
  groups: readonly LedgerGroup[];
  saved: Record<string, number> | undefined;
  onClose: () => void;
}) {
  const [text, setText] = useState(() => seed(groups, saved));
  const [added, setAdded] = useState('');
  const save = useSaveTargets();
  const first = useRef<HTMLInputElement>(null);
  const values = Object.values(text).map((v) => (v.trim() === '' ? 0 : Number(v)));
  const sum = values.reduce((a, b) => a + b, 0);
  const valid = values.every((v) => Number.isFinite(v) && v >= 0 && v <= 100);
  const ready = valid && Math.abs(sum - 100) <= TOLERANCE;
  const add = () => {
    const typed = added.trim();
    // a symbol in capitals; Cash (the group of cash, any case) as the backend names it
    const name =
      dimension !== 'holding'
        ? typed
        : typed.toUpperCase() === 'CASH'
          ? 'Cash'
          : typed.toUpperCase();
    if (name !== '' && !(name in text)) setText({ ...text, [name]: '0' });
    setAdded('');
  };
  return (
    <ModalShell
      title={`Targets by ${label.toLowerCase()}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#targets"
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          const weights = Object.fromEntries(
            Object.entries(text).map(([name, v]) => [name, v.trim() === '' ? 0 : Number(v)]),
          );
          save.mutate({ dimension, weights }, { onSuccess: onClose });
        }}
      >
        <table className={`${planner.table} ${styles.wide}`} aria-label="Target weights">
          <thead>
            <tr>
              <th scope="col">{label}</th>
              <th scope="col" className={styles.num}>
                Now
              </th>
              <th scope="col" className={styles.num}>
                Target %
              </th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(text).map(([name, value], i) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td className={styles.num}>
                  {format(groups.find((g) => g.name === name)?.weight ?? 0, 'fraction')}
                </td>
                <td className={styles.num}>
                  <input
                    ref={i === 0 ? first : undefined}
                    className={`${shell.input} ${styles.small}`}
                    inputMode="decimal"
                    aria-label={`Target for ${name}`}
                    value={value}
                    onChange={(e) => {
                      setText({ ...text, [name]: e.target.value });
                    }}
                  />
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">Total</th>
              <td />
              <td className={styles.num} data-off={ready ? undefined : 'true'}>
                {format(sum, 'percent')}
              </td>
            </tr>
          </tfoot>
        </table>
        <div className={`${styles.member} ${styles.wide}`}>
          <label className={styles.field}>
            {dimension === 'holding' ? 'Add a symbol' : 'Add a group'}
            <input
              className={shell.input}
              value={added}
              maxLength={40}
              onChange={(e) => {
                setAdded(e.target.value);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  add();
                }
              }}
            />
          </label>
          <span />
          <IconButton label="Add" icon={<Plus size={14} />} onClick={add} />
        </div>
        <p className={`${styles.note} ${styles.wide}`}>
          The targets must add up to 100%. Cash is a line of its own (by currency, it is in its
          currency). A fund counts by its basket and never trades: the plan moves the rest.
        </p>
        {save.error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {save.error.message}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={!ready || save.isPending}>
            Save targets
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
