import type { CSSProperties } from 'react';

import { useDailyCloses } from '../api/bars.ts';
import { symbolLine, useSymbolQuote, type SymbolInfo } from '../api/market.ts';
import { useSymbolNote } from '../api/symbolNotes.ts';
import { eventText } from '../calendar/events.ts';
import { formatDay } from './calendar.ts';
import { amountsIn, direction, formatChange, formatPrice, inColor } from './formatNumber.ts';
import styles from './QuickLookCard.module.css';
import { Sparkline } from './Sparkline.tsx';
import { EVENT_DAYS, useSymbolEvents } from './useSymbolEvents.ts';

/** What the quick look says of a symbol (QW6): its name, price and day's change, its last three
 *  months, its next event and the user's note. */
export function QuickLookCard({ info, at }: { info: SymbolInfo; at: CSSProperties }) {
  const { symbol, decimals } = info;
  const quote = useSymbolQuote(symbol).data;
  const closes = useDailyCloses(symbol, EVENT_DAYS);
  const { events, none } = useSymbolEvents(info);
  const note = useSymbolNote(symbol);
  const line = symbolLine(info);
  const next = events[0];
  return (
    <section
      className={styles.card}
      style={{ position: 'fixed', ...at }}
      aria-label={`Quick look: ${info.display}`}
    >
      <p>
        <strong>{info.display}</strong> {info.name}
      </p>
      {line !== null && <p className={styles.about}>{line}</p>}
      <p>
        <strong>{quote?.last == null ? '—' : formatPrice(quote.last, decimals)}</strong>{' '}
        {info.currency}{' '}
        {quote?.change != null && quote.changePct !== null && (
          <span className={styles[direction(quote.change)]}>
            {inColor(formatChange(quote.change, quote.changePct, decimals))}
          </span>
        )}
        {quote?.pending === true ? 'Downloading its history…' : quote?.error}
      </p>
      <div className={styles.chart}>
        <Sparkline values={closes.data ?? []} width={270} height={56} />
      </div>
      <p className={styles.muted}>Closes of the last 3 months</p>
      <p>{next === undefined ? none : `${formatDay(next.date)}: ${eventText(next)}`}</p>
      {note !== undefined && (
        <p className={styles.note} dir="auto">
          {amountsIn(note.note)}
        </p>
      )}
    </section>
  );
}
