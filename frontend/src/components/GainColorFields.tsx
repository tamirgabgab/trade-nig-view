import { useEffect, useState } from 'react';

import { readChartTheme } from '../chart/theme.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Button } from './Button.tsx';
import { format, inColor } from './formatNumber.ts';
import { gainColorNotes } from './gainColors.ts';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './SettingsDialog.module.css';
import { useShownTheme } from './useShownTheme.ts';

/** My colors (QW1): the two colours, how they look as text, and a line when they are hard to tell
 *  apart or close to the correlation's. */
export function GainColorFields() {
  const { gainColor, lossColor, correlation, set } = useSettingsStore();
  const shown = useShownTheme();
  const theme = readChartTheme();
  const [notes, setNotes] = useState({ alike: false, correlation: false });
  // After App wrote the tokens (its layout effect), so the notes are of what is on screen.
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      setNotes(gainColorNotes(document.documentElement));
    });
    return () => {
      cancelAnimationFrame(frame);
    };
  }, [gainColor, lossColor, correlation, shown]);
  return (
    <>
      <div className={styles.colors}>
        <span className={panel.label}>
          <span data-dir="up">{inColor(format(1.23, 'percent', { signed: true }))}</span>{' '}
          <span data-dir="down">{inColor(format(-1.23, 'percent', { signed: true }))}</span>
        </span>
        <label className={styles.color}>
          <input
            type="color"
            className={panel.color}
            value={(gainColor ?? theme.up).toLowerCase()}
            onChange={(event) => {
              set({ gainColor: event.target.value });
            }}
          />
          Gains
        </label>
        <label className={styles.color}>
          <input
            type="color"
            className={panel.color}
            value={(lossColor ?? theme.down).toLowerCase()}
            onChange={(event) => {
              set({ lossColor: event.target.value });
            }}
          />
          Losses
        </label>
        <Button
          disabled={gainColor === null && lossColor === null}
          onClick={() => {
            set({ gainColor: null, lossColor: null });
          }}
        >
          Reset colors
        </Button>
      </div>
      <p className={styles.hint}>
        For numbers, cards and tinted cells, made lighter or darker where the theme needs it. The
        candles stay green and red; Chart › Candles sets them.
      </p>
      {notes.alike && (
        <p className={styles.hint} role="status">
          These two are hard to tell apart; only the sign will say which is a loss.
        </p>
      )}
      {notes.correlation && (
        <p className={styles.hint} role="status">
          Close to the correlation colors; the other pair is under Correlation colors.
        </p>
      )}
    </>
  );
}
