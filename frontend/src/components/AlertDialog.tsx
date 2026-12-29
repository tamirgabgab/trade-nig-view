import { useState } from 'react';

import { useSymbolQuote } from '../api/market.ts';
import { useChartReady } from '../store/chartLoad.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { AlertForm } from './AlertForm.tsx';
import { ModalShell } from './ModalShell.tsx';
import { symbolName } from './symbolName.ts';
import styles from './SyntheticSymbolDialog.module.css';
import { usePresence, type OverlayAttrs } from './usePresence.ts';

/** The Create alert dialog (G8): its form mounts afresh, prefilled, on each opening. Opened from a
 *  symbol's menu (FL1, ADR 0245), it is on that symbol; else on the chart's. */
export function AlertDialog() {
  const seed = useUiStore((s) => (s.modal === 'alert' ? s.symbolSeed : null));
  const { shown, attrs, key } = usePresence(seed);
  if (shown === null) return null;
  return <Opened key={key} seed={shown} attrs={attrs} />;
}

/** One opening: the form, once the price of a symbol that is not the chart's is known. */
function Opened({ seed, attrs }: { seed: string; attrs: OverlayAttrs }) {
  const charted = useChartStore((s) => s.symbol);
  const closeModal = useUiStore((s) => s.closeModal);
  const offChart = seed === '' || seed === charted ? null : seed;
  const quote = useSymbolQuote(offChart);
  // On the chart's symbol the form fills in from its bars, which a page opened first has not loaded.
  useChartReady(offChart === null);
  // Taken once (null: no price): a later poll never takes the form, and what was typed, away.
  const [last, setLast] = useState<number | null>();
  if (last === undefined && !quote.isFetching) setLast(quote.data?.last ?? null);
  if (last !== undefined) return <AlertForm attrs={attrs} offChart={offChart} last={last} />;
  return (
    <ModalShell
      title={`Create alert on ${symbolName(seed)}`}
      attrs={attrs}
      guide="guide-chart#alerts"
      onClose={() => {
        closeModal('alert');
      }}
      className={styles.dialog}
    >
      <div className={styles.form}>
        <p className={styles.hint} role="status" data-late="">
          Loading…
        </p>
      </div>
    </ModalShell>
  );
}
