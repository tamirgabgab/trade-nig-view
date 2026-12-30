import backtest from './BacktestPanel.module.css';
import styles from './SymbolButton.module.css';
import { symbolName } from './symbolName.ts';
import { showOnChart } from './showOnChart.ts';

/** A table's symbol (FL1, ADR 0245): a click charts it (or `onOpen`), a right-click opens its
 *  menu. `text` is what the user typed, where the table shows that and not the symbol's name (the
 *  Portfolio). */
export function SymbolButton({
  symbol,
  text,
  onOpen = showOnChart,
}: {
  symbol: string;
  text?: string;
  onOpen?: (symbol: string) => void;
}) {
  return (
    <button
      type="button"
      className={`${backtest.pick} ${styles.symbol}`}
      data-symbol-menu={symbol}
      onClick={() => {
        onOpen(symbol);
      }}
    >
      {text ?? symbolName(symbol)}
    </button>
  );
}
