import { useSymbols } from '../api/market.ts';
import { isSynthetic, type PairDefinition, type PairOp } from '../api/synthetic.ts';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './SyntheticSymbolDialog.module.css';

const OPS: readonly { id: PairOp; label: string }[] = [
  { id: 'ratio', label: 'Ratio, A / B' },
  { id: 'spread', label: 'Spread, A − B' },
];

/** A pair's two market symbols and its formula (LP7); read only once saved (a pair is its legs:
 *  other legs are another pair). */
export function PairFields({
  def,
  readOnly,
  onChange,
}: {
  def: PairDefinition;
  readOnly: boolean;
  onChange: (change: Partial<PairDefinition>) => void;
}) {
  const symbols = (useSymbols().data ?? []).filter((info) => !isSynthetic(info));
  const groups = [...new Set(symbols.map((info) => info.group))];
  const currency = (symbol: string) => symbols.find((s) => s.symbol === symbol)?.currency;
  const mixed =
    def.a !== '' && def.b !== '' && currency(def.a) !== currency(def.b)
      ? ' The legs are in different currencies: the one in shekels is put in dollars at the ' +
        'rate of the day before each bar.'
      : '';
  const leg = (id: 'a' | 'b', label: string) => (
    <div className={styles.field}>
      <label htmlFor={`synthetic-pair-${id}`}>{label}</label>
      <select
        id={`synthetic-pair-${id}`}
        className={panel.control}
        value={def[id]}
        disabled={readOnly}
        onChange={(event) => {
          onChange({ [id]: event.target.value });
        }}
      >
        <option value="">Pick a symbol…</option>
        {groups.map((group) => (
          <optgroup key={group} label={group}>
            {symbols
              .filter((info) => info.group === group)
              .map((info) => (
                <option key={info.symbol} value={info.symbol}>
                  {info.display} · {info.name}
                </option>
              ))}
          </optgroup>
        ))}
      </select>
    </div>
  );
  return (
    <>
      {leg('a', 'Symbol A')}
      {leg('b', 'Symbol B')}
      <div className={styles.field}>
        <label htmlFor="synthetic-pair-op">Formula</label>
        <select
          id="synthetic-pair-op"
          className={panel.control}
          value={def.op}
          disabled={readOnly}
          onChange={(event) => {
            onChange({ op: event.target.value === 'spread' ? 'spread' : 'ratio' });
          }}
        >
          {OPS.map((op) => (
            <option key={op.id} value={op.id}>
              {op.label}
            </option>
          ))}
        </select>
      </div>
      <p className={styles.hint}>
        On the bars both symbols have, never filled; adjusted as the chart is. A pair has no true
        range inside a bar (the legs’ highs need not come at the same moment), so it is drawn as a
        line. No volume. Typing AAPL/SPY or AAPL-SPY in the symbol search opens one too.{mixed}
      </p>
    </>
  );
}
