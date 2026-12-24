import { useState } from 'react';

import { useSymbols } from '../api/market.ts';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './SettingsDialog.module.css';
import { symbolName } from './symbolName.ts';
import { searchSymbols } from './symbolSearch.ts';

/**
 * A setting that is a symbol: a known ticker or short name is kept as it is typed, and leaving the
 * field shows the kept one again. With `onClear` it may be left empty.
 */
export function SymbolField({
  id,
  label,
  symbol,
  describedBy,
  onPick,
  onClear,
}: {
  id: string;
  label: string;
  symbol: string | undefined;
  describedBy: string;
  onPick: (symbol: string) => void;
  onClear?: () => void;
}) {
  const symbols = useSymbols().data ?? [];
  const [typed, setTyped] = useState<string | null>(null);
  const text = typed ?? (symbol === undefined ? '' : symbolName(symbol));
  const known = (value: string) => {
    const t = value.trim().toUpperCase();
    return symbols.find((s) => s.symbol === t || s.display.toUpperCase() === t);
  };
  const empty = onClear !== undefined && text.trim() === '';
  const matches = searchSymbols(symbols, text)
    .flatMap((g) => g.symbols)
    .slice(0, 20);
  return (
    <div className={`${panel.field} ${styles.wide}`}>
      <label htmlFor={id} className={panel.label}>
        {label}
      </label>
      <input
        id={id}
        className={panel.control}
        list={`${id}-list`}
        autoComplete="off"
        value={text}
        aria-invalid={!empty && symbols.length > 0 && known(text) === undefined}
        aria-describedby={describedBy}
        onChange={(event) => {
          setTyped(event.target.value);
          const info = known(event.target.value);
          if (info !== undefined) onPick(info.symbol);
        }}
        onBlur={() => {
          if (typed !== null && empty) onClear();
          setTyped(null);
        }}
        onKeyDown={(event) => {
          // Esc closes the dialog, at once under Reduced motion: an emptied field is kept first.
          if (event.key === 'Escape') event.currentTarget.blur();
        }}
      />
      <datalist id={`${id}-list`}>
        {matches.map((s) => (
          <option key={s.symbol} value={s.display}>
            {s.name}
          </option>
        ))}
      </datalist>
    </div>
  );
}
