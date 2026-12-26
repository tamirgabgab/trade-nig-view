import type { SymbolInfo } from '../api/market.ts';
import { useSymbolPage } from '../api/symbolPage.ts';
import day from '../day/Day.module.css';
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
  const page = useSymbolPage(symbol);
  return (
    <>
      <div className={day.columns}>
        <div className={day.column}>
          <SymbolHoldings symbol={symbol} page={page} />
          <SymbolThesis symbol={symbol} page={page} />
          <SymbolDid info={info} page={page} />
        </div>
        <div className={day.column}>
          <SymbolNote symbol={symbol} />
          <SymbolAlerts symbol={symbol} page={page} />
          <SymbolEvents info={info} />
          <SymbolHeadlines info={info} />
        </div>
      </div>
      <SymbolFolds info={info} />
    </>
  );
}
