import { useHalts } from '../api/halts.ts';
import { Badge } from './Badge.tsx';
import styles from './SyntheticBadge.module.css';
import { haltText } from './haltText.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

/**
 * "Halted" or "LULD pause" next to a symbol halted now, "Resumed" for a few minutes after (E8,
 * ADR 0078). `full` says the reason, the time and the delay in the text (the chart's legend);
 * otherwise in the title, for a narrow row (the watchlist). Nothing while the symbol trades.
 */
export function HaltBadge({ symbol, full = false }: { symbol: string; full?: boolean }) {
  const halts = useHalts().data;
  const zone = useDisplayTimeZone();
  const halt = halts?.bySymbol.get(symbol);
  if (halts === undefined || halt === undefined) return null;
  const [label, line] = haltText(halt, halts.delayS, zone);
  return (
    <Badge className={styles.beside} tone={halt.end === null ? 'down' : 'neutral'} title={line}>
      {full ? line : label}
      {!full && <span className="visually-hidden">: {line}</span>}
    </Badge>
  );
}
