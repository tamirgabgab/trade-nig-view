import styles from './StrategyPanel.module.css';

/** A board's symbols, typed with commas or spaces and taken on leaving the field: from `least` of
 *  them (fewer: nothing changes) to `most`. */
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
  return (
    <label className={styles.stack}>
      Symbols
      <input
        className={styles.wideInput}
        defaultValue={symbols.join(', ')}
        key={symbols.join()}
        aria-label="Symbols"
        onBlur={(event) => {
          const typed = event.target.value
            .split(/[\s,]+/)
            .map((s) => s.trim().toUpperCase())
            .filter((s) => s !== '');
          if (typed.length >= least) onChange(typed.slice(0, most));
        }}
      />
    </label>
  );
}
