import { useSymbols } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { currencySign } from './formatNumber.ts';

/** The sign of the chart symbol's currency (₪ for a TA stock, $ for a US one), for the chart's
 *  money fields (UX2): undefined until the symbol list has loaded. */
export function useChartCurrency(): string | undefined {
  const symbol = useChartStore((s) => s.symbol);
  const code = useSymbols().data?.find((s) => s.symbol === symbol)?.currency;
  return code === undefined ? undefined : currencySign(code);
}
