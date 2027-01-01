import { useInbox } from '../api/inbox.ts';
import { useSymbolQuote, useSymbols } from '../api/market.ts';
import { VIEW_NAME } from '../routes.ts';
import { useChartStore } from '../store/chartStore.ts';
import { onPhone } from '../store/onPhone.ts';
import { useUiStore } from '../store/uiStore.ts';
import { windowRole } from '../store/windowRole.ts';
import { format, formatPrice } from './formatNumber.ts';
import { symbolName } from './symbolName.ts';
import { unreadText } from './unreadText.ts';

/**
 * The window's title (FL1, ADR 0245): on the chart its symbol, price and day's change, on a page
 * the page's name alone (never an amount or a holding), after the bell's unread count. React puts
 * its `<title>` before index.html's. No colour says a loss here, so its minus stays (`inColor`).
 */
export function WindowTitle() {
  const view = useUiStore((s) => s.view);
  const symbol = useChartStore((s) => s.symbol);
  const decimals = useSymbols().data?.find((s) => s.symbol === symbol)?.decimals ?? 2;
  // A phone's app has no title to read it in (PH4).
  const quote = useSymbolQuote(view === 'chart' && !onPhone() ? symbol : null, true).data;
  const unread = useInbox().data?.unread ?? 0;
  const words = [view === 'chart' ? symbolName(symbol) : VIEW_NAME[view]];
  if (quote !== undefined && quote.last !== null) {
    words.push(formatPrice(quote.last, decimals));
    if (quote.changePct !== null) words.push(format(quote.changePct, 'percent', { signed: true }));
  }
  const count = unread > 0 ? `(${unreadText(unread)}) ` : '';
  const second = windowRole === 'follow' ? ' · Second window' : '';
  return <title>{`${count}${words.join(' ')}${second} · ChartLab`}</title>;
}
