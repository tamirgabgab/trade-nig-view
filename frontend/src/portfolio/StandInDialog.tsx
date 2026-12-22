import { useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { useSaveStandIn, type LedgerStandIn, type LedgerStressHolding } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import { STAND_IN_HOWS } from './ledgerView.ts';
import styles from './Portfolio.module.css';

/** What stands for a holding before it had prices (RM5): the user's choice, or the suggestion. */
export function StandInDialog({
  holding,
  onClose,
}: {
  holding: LedgerStressHolding;
  onClose: () => void;
}) {
  const now = holding.chosen ?? holding.suggested;
  const [symbol, setSymbol] = useState(now?.symbol ?? '');
  // A beta suggested but not in use could not be read (a young or a typed holding): not offered.
  const used = now !== null && holding.parts.some((p) => p.how === now.how);
  const [how, setHow] = useState<LedgerStandIn['how']>(
    now === null || (now.how === 'beta' && !used) ? 'asis' : now.how,
  );
  const save = useSaveStandIn();
  const first = useRef<HTMLInputElement>(null);
  return (
    <ModalShell
      title={`Stand-in of ${holding.symbol}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#what-stands-for-a-young-holding"
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(
            { symbol: holding.symbol, body: { symbol: symbol.trim(), how } },
            { onSuccess: onClose },
          );
        }}
      >
        <p className={`${styles.note} ${styles.wide}`}>
          Its moves are used for {holding.symbol} on the days before {holding.symbol} had prices. If
          it is younger too, the suggestions fill what is before it. For a fund in shekels, how it
          is used also says whether the fund carries the dollar.
        </p>
        <label className={styles.field}>
          Security
          <input
            ref={first}
            className={shell.input}
            value={symbol}
            placeholder="SPY"
            required
            onChange={(e) => {
              setSymbol(e.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          How it is used
          <select
            className={shell.input}
            value={how}
            onChange={(e) => {
              setHow(e.target.value as LedgerStandIn['how']);
            }}
          >
            {Object.entries(STAND_IN_HOWS).map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {save.error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {errorText(save.error)}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          {holding.chosen !== null && (
            <Button
              onClick={() => {
                save.mutate({ symbol: holding.symbol, body: null }, { onSuccess: onClose });
              }}
            >
              Use the suggestion
            </Button>
          )}
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={save.isPending}>
            Save stand-in
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
