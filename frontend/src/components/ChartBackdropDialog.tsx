import { useSymbols } from '../api/market.ts';
import { useBackdropImageStore } from '../store/backdropImageStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  setChartBackdrop,
  shownCharts,
  useChartSetting,
  useWorkspaceStore,
} from '../store/workspaceStore.ts';
import { BackdropGallery } from './BackdropGallery.tsx';
import styles from './ChartBackdropDialog.module.css';
import { ModalShell } from './ModalShell.tsx';
import settings from './SettingsDialog.module.css';
import { usePresence, type OverlayAttrs } from './usePresence.ts';

/** One chart's own background (ER5), from its right-click menu: the gallery with "As in
 *  Settings" first, kept in the layout. */
export function ChartBackdropDialog() {
  const open = useUiStore((s) => s.modal === 'chartBackdrop');
  const slot = useUiStore((s) => s.backdropSlot);
  const closeModal = useUiStore((s) => s.closeModal);
  const { shown, attrs } = usePresence(open ? slot : null);
  if (shown === null) return null;
  return (
    <Picker
      slot={shown}
      attrs={attrs}
      onClose={() => {
        closeModal('chartBackdrop');
      }}
    />
  );
}

function Picker({
  slot,
  attrs,
  onClose,
}: {
  slot: number;
  attrs: OverlayAttrs;
  onClose: () => void;
}) {
  const own = useChartSetting(slot, 'backdrop');
  const symbol = useChartSetting(slot, 'symbol');
  const interval = useChartSetting(slot, 'interval');
  const display = useSymbols().data?.find((s) => s.symbol === symbol)?.display ?? symbol;
  const inherited = useSettingsStore((s) => s.backdrop);
  const several = useWorkspaceStore((s) => shownCharts(s) > 1);
  const noImage = useBackdropImageStore((s) => s.image === null);
  return (
    <ModalShell
      title={`Background · ${several ? `Chart ${String(slot + 1)} · ` : ''}${display} · ${interval}`}
      attrs={attrs}
      onClose={onClose}
      className={styles.dialog}
      guide="guide-chart#the-chart-area"
    >
      <div className={styles.body}>
        <p className={settings.hint}>
          This chart only, kept in the layout. As in Settings follows Settings › Appearance.
        </p>
        <BackdropGallery
          value={own}
          inherited={inherited}
          onChange={(backdrop) => {
            setChartBackdrop(slot, backdrop);
          }}
        />
        {own === 'image' && noImage && (
          <p className={settings.hint}>No image yet: add one in Settings › Appearance.</p>
        )}
      </div>
    </ModalShell>
  );
}
