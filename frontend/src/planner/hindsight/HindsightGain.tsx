import styles from '../Planner.module.css';
import { signedShekels } from '../plannerFormat.ts';

/** Less than half an agora shows as nothing, so it is no loss. */
const SHOWS = 0.005;

/** A sum with its sign, a loss in its colour. */
export function HindsightGain({ value }: { value: number }) {
  return <span className={value <= -SHOWS ? styles.bad : undefined}>{signedShekels(value)}</span>;
}
