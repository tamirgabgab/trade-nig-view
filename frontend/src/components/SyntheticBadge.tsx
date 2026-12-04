import { Badge } from './Badge.tsx';
import styles from './SyntheticBadge.module.css';

/** "SYN" next to a synthetic symbol's ticker, wherever it is listed: an invented series. */
export function SyntheticBadge() {
  return (
    <Badge className={styles.beside} role="img" aria-label="Synthetic">
      SYN
    </Badge>
  );
}
