import { useState } from 'react';

import { plural } from './formatNumber.ts';
import styles from './StrategyPanel.module.css';

/** A board's symbols, typed with commas or spaces and taken on leaving the field, to `most` of
 *  them. Fewer than `least` are refused, and Run waits (`useHeldSubmit`), as on a refused number. */
export function SymbolsField({
  symbols,
  least,
  most,
  onChange,
}: {
  symbols: readonly string[];
  least: number;
  most: number;
  onChange: (symbols: string[]) => void;
}) {
  // The list the typed one was refused beside: another list, picked or by default, clears it.
  const [refused, setRefused] = useState<string | null>(null);
  const list = symbols.join();
  const few = refused === list;
  return (
    <label className={styles.stack}>
      Symbols
      <input
        className={styles.wideInput}
        defaultValue={symbols.join(', ')}
        key={list}
        aria-label="Symbols"
        aria-invalid={few}
        aria-describedby={few ? 'symbols-few' : undefined}
        data-refused={few ? '' : undefined}
        onBlur={(event) => {
          const typed = event.target.value
            .split(/[\s,]+/)
            .map((s) => s.trim().toUpperCase())
            .filter((s) => s !== '');
          setRefused(typed.length < least ? list : null);
          if (typed.length >= least) onChange(typed.slice(0, most));
        }}
      />
      {few && (
        <span id="symbols-few" className={styles.error}>
          At least {plural(least, 'symbol')}.
        </span>
      )}
    </label>
  );
}
