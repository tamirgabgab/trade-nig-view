import { ModalShell } from '../components/ModalShell.tsx';
import { PanelBody } from '../components/PanelBody.tsx';
import { RAIL_ENTRIES } from '../components/railItems.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Phone.module.css';
import { PhoneWatchlist } from './PhoneWatchlist.tsx';

/** The chart's side panel on the phone (PH3): a sheet over it with the tab asked for, and no rail.
 *  Of the computer's tabs the phone has the watchlists and the news. */
export function PhonePanel() {
  const open = useUiStore((s) => s.watchlist.floating);
  const tab = useUiStore((s) => s.sidebarTab);
  const close = useUiStore((s) => s.closeFloatingWatchlist);
  if (!open) return null;
  const title = RAIL_ENTRIES.find((e) => e.id === tab)?.title ?? '';
  return (
    <ModalShell title={title} onClose={close} className={styles.panel}>
      {tab === 'watchlist' ? (
        <PhoneWatchlist onPick={close} />
      ) : tab === 'news' ? (
        <div className={styles.rows}>
          <PanelBody tab={tab} />
        </div>
      ) : (
        <div className={styles.rows}>{title} is not on the phone. Open it on the computer.</div>
      )}
    </ModalShell>
  );
}
