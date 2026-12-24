import { useRef, useState } from 'react';

import { useSymbols } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import confirm from './ConfirmDialog.module.css';
import { readInterval } from './intervalEntry.ts';
import shell from './ModalShell.module.css';
import { ModalShell } from './ModalShell.tsx';
import styles from './NameDialog.module.css';
import { usePresence, type OverlayAttrs } from './usePresence.ts';

/** The interval by the keyboard (QW6): a comma on the chart opens it, Enter charts it. */
export function IntervalDialog() {
  const open = useUiStore((s) => s.modal === 'interval');
  const { shown, attrs, key } = usePresence(open ? true : null);
  return shown === null ? null : <IntervalForm key={key} attrs={attrs} />;
}

function IntervalForm({ attrs }: { attrs: OverlayAttrs }) {
  const symbol = useChartStore((s) => s.symbol);
  const info = useSymbols().data?.find((s) => s.symbol === symbol);
  const locked = useReplayStore((s) => s.mode !== 'off');
  const closeModal = useUiStore((s) => s.closeModal);
  const [text, setText] = useState('');
  const [error, setError] = useState<string | null>(null);
  const ref = useRef<HTMLInputElement>(null);
  const close = () => {
    closeModal('interval');
  };
  return (
    <ModalShell
      title="Interval"
      attrs={attrs}
      initialFocus={ref}
      onClose={close}
      closeButton={false}
      className={confirm.confirm}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          const read = locked ? { error: 'Locked during bar replay.' } : readInterval(text, info);
          if ('error' in read) {
            setError(read.error);
            return;
          }
          useChartStore.getState().setInterval(read.interval);
          close();
        }}
      >
        <label className={styles.label} htmlFor="interval-entry">
          Interval of the chart
        </label>
        <input
          id="interval-entry"
          ref={ref}
          className={shell.input}
          autoComplete="off"
          value={text}
          aria-invalid={error !== null}
          aria-describedby="interval-entry-says"
          onChange={(event) => {
            setText(event.target.value);
            setError(null);
          }}
        />
        <p
          key={error}
          id="interval-entry-says"
          className={error === null ? styles.label : styles.error}
          role={error === null ? undefined : 'alert'}
        >
          {error ?? '15, 4h, D, W or M, then Enter'}
        </p>
      </form>
    </ModalShell>
  );
}
