import { equityLabel, useEquityStore } from '../store/equityStore.ts';
import { Badge } from './Badge.tsx';
import styles from './SyntheticBadge.module.css';

/** "ESPP", "RSU" or "ESPP·RSU" beside the employer's stock, wherever it is listed (ES2). */
export function EquityBadge({ symbol }: { symbol: string }) {
  const label = useEquityStore((s) => equityLabel(symbol, s));
  if (label === null) return null;
  return (
    <Badge className={styles.beside} title={`The employer's ${label} stock (Planner › Equity)`}>
      {label}
    </Badge>
  );
}
