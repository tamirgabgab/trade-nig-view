import type { Quote, SymbolInfo } from '../api/market.ts';
import { format, formatSigned, inColor } from '../components/formatNumber.ts';
import { Explained } from './Explained.tsx';
import { useQuoteFacts } from './useQuoteFacts.ts';

/** A quote's change as `formatChange` writes it, "+0.18 (+0.77%)", each number with where it comes
 *  from (WV8). */
export function QuoteChange({ info, quote }: { info: SymbolInfo; quote: Quote }) {
  const facts = useQuoteFacts(info, quote);
  if (quote.change === null || quote.changePct === null) return null;
  return (
    <>
      <Explained of={facts.change} value={quote.change}>
        {inColor(formatSigned(quote.change, info.decimals))}
      </Explained>{' '}
      (
      <Explained of={facts.percent} value={quote.changePct}>
        {inColor(format(quote.changePct, 'percent', { signed: true }))}
      </Explained>
      )
    </>
  );
}
