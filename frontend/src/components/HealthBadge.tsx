import { useHealth } from '../api/health.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './BottomBar.module.css';
import { format, plural } from './formatNumber.ts';

/** The backend's dot, in the top bar on every view (UX5): green when it answers, red with its words
 *  when it does not, and amber with their number while background services are late or fail (DH8).
 *  A click opens the Status page, which says which. */
export function HealthBadge() {
  const { data, down, isError } = useHealth();

  let state: 'pending' | 'ok' | 'attention' | 'down' = 'pending';
  let text = 'API …';
  let title = 'Checking backend connection';
  let services = 'Open the status of the background services';
  if (down || isError) {
    state = 'down';
    text = 'API down';
    title = "ChartLab's server does not answer";
  } else if (data !== undefined) {
    state = 'ok';
    text = data.offline ? 'API offline data' : 'API';
    title = `Backend v${data.version}${data.offline ? ' (OFFLINE=1, fixtures only)' : ''}`;
    if (data.attention > 0) {
      state = 'attention';
      services = `${plural(data.attention, 'background service')} ${data.attention === 1 ? 'needs' : 'need'} attention: open the status`;
    }
  }

  return (
    <span
      className={[styles.badge, state === 'pending' ? '' : styles[state]].join(' ')}
      role="status"
      title={state === 'attention' ? `${title}. ${services}` : title}
      aria-label={text}
      data-state={state}
    >
      <button
        type="button"
        className={styles.statusButton}
        aria-label={services}
        onClick={() => {
          useUiStore.getState().setView('status');
        }}
      >
        <span className={styles.dot} aria-hidden="true" />
        {state === 'attention' && format(data?.attention ?? 0, 'count')}
        {state === 'down' && <span className={styles.badgeText}>{text}</span>}
      </button>
    </span>
  );
}
