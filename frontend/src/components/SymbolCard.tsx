import { ChevronDown, FileText, StickyNote } from 'lucide-react';
import { useState } from 'react';

import { useSymbols, useShownQuotes } from '../api/market.ts';
import { useSymbolNote } from '../api/symbolNotes.ts';
import { isSynthetic } from '../api/synthetic.ts';
import { Explained } from '../explain/Explained.tsx';
import { QuoteChange } from '../explain/QuoteChange.tsx';
import { useQuoteFacts } from '../explain/useQuoteFacts.ts';
import { useChartStore } from '../store/chartStore.ts';
import { replayedSymbol, useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { formatDay } from './calendar.ts';
import { amountsIn, direction, formatPrice } from './formatNumber.ts';
import { MarketStatus } from './MarketStatus.tsx';
import { EquityBadge } from './EquityBadge.tsx';
import { SyntheticBadge } from './SyntheticBadge.tsx';
import { RangeBar } from './RangeBar.tsx';
import styles from './SymbolCard.module.css';
import { usePriceFlash } from './usePriceFlash.ts';

/** Details of the charted symbol under the watchlist: price, ranges and market status. */
export function SymbolCard() {
  const symbol = useChartStore((s) => s.symbol);
  const info = useSymbols().data?.find((s) => s.symbol === symbol);
  const quote = useShownQuotes().data?.find((q) => q.symbol === symbol);
  const [open, setOpen] = useState(true);
  const flash = usePriceFlash(quote?.last ?? null, symbol);
  const facts = useQuoteFacts(info, quote);
  const note = useSymbolNote(symbol);
  const replayed = useReplayStore(replayedSymbol) === symbol;
  if (info === undefined) return null;
  const last = quote?.last ?? null;
  const tone = styles[direction(quote?.change ?? null)] ?? '';

  return (
    <section className={styles.card} aria-label="Symbol details">
      <button
        type="button"
        className={styles.header}
        aria-expanded={open}
        onClick={() => {
          setOpen(!open);
        }}
      >
        <span className={styles.symbol}>{info.display}</span>
        <span className={styles.name}>{info.name}</span>
        <ChevronDown size={16} className={styles.chevron} aria-hidden="true" />
      </button>
      {open && (
        <div className={styles.body}>
          <div className={styles.priceRow}>
            <Explained of={facts.last} value={last}>
              <span
                key={flash.tick}
                className={styles.price}
                data-flash={flash.direction ?? undefined}
              >
                {last === null ? '—' : formatPrice(last, info.decimals)}
              </span>
            </Explained>
            <span className={styles.currency}>{info.currency}</span>
            {quote?.change != null && quote.changePct !== null && (
              <span className={tone}>
                <QuoteChange info={info} quote={quote} />
              </span>
            )}
          </div>
          <div className={styles.meta}>
            {isSynthetic(info) ? <SyntheticBadge /> : <MarketStatus info={info} />}
            <EquityBadge symbol={info.symbol} />
            <span>{info.exchange}</span>
          </div>
          {last !== null && (
            <>
              <RangeBar
                label="Day's range"
                low={quote?.dayLow ?? null}
                high={quote?.dayHigh ?? null}
                value={last}
                decimals={info.decimals}
              />
              <RangeBar
                label="52-week range"
                low={quote?.low52w ?? null}
                high={quote?.high52w ?? null}
                value={last}
                decimals={info.decimals}
              />
            </>
          )}
          <div className={styles.note}>
            {note !== undefined && (
              <>
                <p dir="auto">{amountsIn(note.note)}</p>
                <span className={styles.noteDate}>
                  Updated {formatDay(note.updated_at.slice(0, 10))}
                </span>
              </>
            )}
            <button
              type="button"
              className={styles.noteEdit}
              onClick={() => {
                useUiStore.getState().openModal('symbolNote', symbol);
              }}
            >
              <StickyNote size={12} aria-hidden="true" />
              {note === undefined ? 'Add note' : 'Edit note'}
            </button>
            <button
              type="button"
              className={styles.noteEdit}
              disabled={replayed}
              title={replayed ? 'After the replay' : 'What you hold, did and wrote of it'}
              onClick={() => {
                useUiStore.getState().openPage('symbol', symbol);
              }}
            >
              <FileText size={12} aria-hidden="true" />
              Open its page
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
