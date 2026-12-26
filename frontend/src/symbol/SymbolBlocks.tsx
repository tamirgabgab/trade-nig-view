import type { SymbolInfo } from '../api/market.ts';
import { useSymbolPage } from '../api/symbolPage.ts';
import day from '../day/Day.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import { SymbolAlerts } from './SymbolAlerts.tsx';
import { SymbolDid } from './SymbolDid.tsx';
import { SymbolEvents } from './SymbolEvents.tsx';
import { SymbolFolds } from './SymbolFolds.tsx';
import { SymbolHeadlines } from './SymbolHeadlines.tsx';
import { SymbolHoldings } from './SymbolHoldings.tsx';
import { SymbolNote } from './SymbolNote.tsx';
import { SymbolThesis } from './SymbolThesis.tsx';

/** What the app has of a symbol (WV7), always in one order: what is the user's first. */
export function SymbolBlocks({ info }: { info: SymbolInfo }) {
  const { symbol } = info;
  const { data, error } = useSymbolPage(symbol);
  return (
    <>
      <Failed error={error} what="A part of the page could not be read" />
      <div className={day.columns}>
        <div className={day.column}>
          <SymbolHoldings symbol={symbol} names={data?.names} />
          <SymbolThesis symbol={symbol} names={data?.names} />
          <SymbolDid info={info} names={data?.names} />
        </div>
        <div className={day.column}>
          <SymbolNote symbol={symbol} />
          <SymbolAlerts symbol={symbol} page={data} />
          <SymbolEvents info={info} />
          <SymbolHeadlines info={info} />
        </div>
      </div>
      <SymbolFolds info={info} />
    </>
  );
}
