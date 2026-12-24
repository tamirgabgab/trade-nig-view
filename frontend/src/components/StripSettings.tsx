import { STRIP_MAX } from '../store/generalSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './SettingsDialog.module.css';
import { SymbolField } from './SymbolField.tsx';

/** Settings › General › Market strip (QW6, ADR 0256): whether the pages' top bar shows it, and its
 *  symbols in their order. */
export function StripSettings() {
  const general = useSettingsStore((s) => s.general);
  const setAll = useSettingsStore((s) => s.set);
  const { strip } = general;
  const setStrip = (patch: Partial<typeof strip>) => {
    setAll({ general: { ...general, strip: { ...strip, ...patch } } });
  };
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Market strip</legend>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={strip.show}
          onChange={(event) => {
            setStrip({ show: event.target.checked });
          }}
        />
        Show it in the pages’ top bar
      </label>
      {/* The symbols and one empty field, while there is room for another. */}
      {[...strip.symbols, undefined].slice(0, STRIP_MAX).map((symbol, i) => (
        <SymbolField
          key={i}
          id={`general-strip-${String(i + 1)}`}
          label={`Symbol ${format(i + 1, 'count')}`}
          symbol={symbol}
          describedBy="general-strip-hint"
          onPick={(picked) => {
            if (strip.symbols.includes(picked)) return;
            const symbols = [...strip.symbols];
            symbols[i] = picked;
            setStrip({ symbols });
          }}
          onClear={() => {
            setStrip({ symbols: strip.symbols.filter((_, at) => at !== i) });
          }}
        />
      ))}
      <p id="general-strip-hint" className={styles.hint}>
        Each with its last price and its day’s change, on every page but the chart. An empty field
        shows nothing, and a narrow window shows the first ones.
      </p>
    </fieldset>
  );
}
