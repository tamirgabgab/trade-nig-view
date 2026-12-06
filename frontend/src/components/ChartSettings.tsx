import { readChartTheme } from '../chart/theme.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Button } from './Button.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './SettingsDialog.module.css';

/** Settings › Chart: the candle colours, the last-price line and the volume. */
export function ChartSettings() {
  const settings = useSettingsStore();
  const theme = readChartTheme();
  return (
    <>
      <div className={styles.colors}>
        <span className={panel.label}>Candles</span>
        <label className={styles.color}>
          <input
            type="color"
            className={panel.color}
            value={(settings.upColor ?? theme.up).toLowerCase()}
            onChange={(event) => {
              settings.set({ upColor: event.target.value });
            }}
          />
          Up
        </label>
        <label className={styles.color}>
          <input
            type="color"
            className={panel.color}
            value={(settings.downColor ?? theme.down).toLowerCase()}
            onChange={(event) => {
              settings.set({ downColor: event.target.value });
            }}
          />
          Down
        </label>
        <Button
          disabled={settings.upColor === null && settings.downColor === null}
          onClick={() => {
            settings.set({ upColor: null, downColor: null });
          }}
        >
          Reset colors
        </Button>
      </div>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={settings.lastPriceLine}
          onChange={(event) => {
            settings.set({ lastPriceLine: event.target.checked });
          }}
        />
        Last price line
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={settings.volume}
          onChange={(event) => {
            settings.set({ volume: event.target.checked });
          }}
        />
        Volume
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={settings.quietVolume}
          disabled={!settings.volume}
          onChange={(event) => {
            settings.set({ quietVolume: event.target.checked });
          }}
        />
        Quiet volume (lower and fainter)
      </label>
    </>
  );
}
