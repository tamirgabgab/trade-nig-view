import { useLiveStore } from '../api/live.ts';
import styles from './BottomBar.module.css';

/** The live-price stream's state (A3); nothing when there is no stream. */
export function LiveBadge() {
  const status = useLiveStore((s) => s.status);
  if (status === null) return null;
  const state = { live: 'ok', connecting: 'pending', error: 'down' }[status.state];
  const text = { live: 'Live', connecting: 'Live …', error: 'Live off' }[status.state];
  const count =
    `${String(status.streamed.length)} symbols trade by trade` +
    (status.polled.length > 0 ? `, ${String(status.polled.length)} every 5 s` : '');
  const live = `Live prices from IEX, one venue: ${count}. The stored bars stay consolidated (SIP).`;
  const title =
    status.state === 'live'
      ? [live, status.detail].filter(Boolean).join(' ')
      : status.detail || 'Connecting to the live prices (IEX)';
  return (
    <span
      className={[styles.badge, state === 'pending' ? '' : styles[state]].join(' ')}
      role="status"
      title={title}
      aria-label={text}
      data-state={state}
    >
      <span className={styles.dot} aria-hidden="true" />
      <span className={styles.badgeText}>{text}</span>
    </span>
  );
}
