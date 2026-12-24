import { useLiveQuotes, useSymbols } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { direction, format, formatPrice, inColor } from './formatNumber.ts';
import styles from './MarketStrip.module.css';

/**
 * The market strip (QW6, ADR 0257): up to four symbols of the user's choice with their last price
 * and day's change, in the pages' top bar, where the chart's tools are not. It takes the bar's free
 * room, and what does not fit is not shown. A click charts the symbol.
 */
export function MarketStrip() {
  const strip = useSettingsStore((s) => s.general.strip.symbols);
  const symbols = useSymbols().data;
  // A symbol that is no longer known (a deleted synthetic one) has nothing to show.
  const shown = strip.flatMap((symbol) => symbols?.find((s) => s.symbol === symbol) ?? []);
  const quotes = useLiveQuotes(shown.map((s) => s.symbol)).data;
  return (
    <ul className={styles.strip} aria-label="Market strip">
      {shown.map((info) => {
        const quote = quotes?.find((q) => q.symbol === info.symbol);
        const price = quote?.last == null ? '—' : formatPrice(quote.last, info.decimals);
        const change =
          quote?.changePct == null ? '' : format(quote.changePct, 'percent', { signed: true });
        return (
          <li key={info.symbol}>
            <button
              type="button"
              data-symbol-menu={info.symbol}
              aria-label={`${info.display} ${price} ${change}: ${info.name}. Chart it`}
              onClick={() => {
                useChartStore.getState().setSymbol(info.symbol);
                useUiStore.getState().setView('chart');
              }}
            >
              <strong>{info.display}</strong> <span>{price}</span>{' '}
              <span className={styles[direction(quote?.changePct ?? null)]}>{inColor(change)}</span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
