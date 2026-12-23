import { useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { useWriteThesis, type LedgerTheses } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import confirm from '../components/ConfirmDialog.module.css';
import { plural } from '../components/formatNumber.ts';
import { localToday } from '../components/lessonsView.ts';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import styles from './Portfolio.module.css';
import { ThesisFields, type ThesisText } from './ThesisFields.tsx';

type Row = LedgerTheses['symbols'][number];

/** Writes a symbol's thesis, or its next version (RM9, ADR 0241): the ones before it stay, each
 *  with its day. With no `row`, of a symbol typed here (one not bought yet). */
export function ThesisDialog({
  row,
  review,
  onClose,
}: {
  row: Row | null;
  /** The day a review is offered on. */
  review: string;
  onClose: () => void;
}) {
  const [now, ...earlier] = row?.versions ?? [];
  const [symbol, setSymbol] = useState(row?.symbol ?? '');
  const today = localToday();
  const [text, setText] = useState<ThesisText>({
    why: now?.why ?? '',
    sell_when: now?.sell_when ?? '',
    // A day still ahead stays; a review that is due gets the next.
    review: now !== undefined && now.review > today ? now.review : review,
  });
  const write = useWriteThesis();
  const first = useRef<HTMLInputElement>(null);
  const named = symbol.trim().toUpperCase();
  return (
    <ModalShell
      title={row === null ? 'Write a thesis' : `Thesis of ${row.symbol}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#theses"
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          write.mutate({ symbol: named, thesis: text }, { onSuccess: onClose });
        }}
      >
        {row === null && (
          <label className={styles.field}>
            Symbol
            <input
              ref={first}
              className={shell.input}
              value={symbol}
              maxLength={32}
              required
              onChange={(e) => {
                setSymbol(e.target.value);
              }}
            />
          </label>
        )}
        <ThesisFields value={text} onChange={setText} today={today} />
        {earlier.length > 0 && (
          <details className={styles.wide}>
            <summary className={styles.note}>
              {plural(earlier.length, 'earlier version')} of it
            </summary>
            <ul className={styles.list}>
              {earlier.map((v, i) => (
                <li key={`${v.written}-${String(i)}`} dir="auto">
                  {formatDay(v.written)}: {v.why}
                  {v.sell_when !== '' && ` / ${v.sell_when}`}
                </li>
              ))}
            </ul>
          </details>
        )}
        {write.error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {errorText(write.error)}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            type="submit"
            disabled={write.isPending || text.why.trim() === '' || named === ''}
          >
            Save thesis
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
