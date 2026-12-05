import { useState } from 'react';

import { readChartTheme } from '../chart/theme.ts';
import { TIME_ZONES, useSettingsStore, type TimeZoneSetting } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { AboutSettings } from './AboutSettings.tsx';
import { AppearanceSettings } from './AppearanceSettings.tsx';
import { DataSettings } from './DataSettings.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { ModalShell } from './ModalShell.tsx';
import styles from './SettingsDialog.module.css';
import { usePresence } from './usePresence.ts';
import { Button } from './Button.tsx';

const zoneLabel = (zone: TimeZoneSetting) =>
  zone === 'exchange' ? 'Exchange (the symbol’s own)' : zone.replace('_', ' ');

const TABS = [
  ['chart', 'Chart'],
  ['appearance', 'Appearance'],
  ['data', 'Data'],
  ['about', 'About'],
] as const;

/** Settings (the gear), live: Chart (time zone, candle colours, last-price line, volume),
 *  Appearance (theme, accent, text size, chart background), Data (the backups, M0) and About (the
 *  chart library's attribution, ADR 0101). */
export function SettingsDialog() {
  const open = useUiStore((s) => s.modal === 'settings');
  const closeModal = useUiStore((s) => s.closeModal);
  const settings = useSettingsStore();
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('chart');
  // Opened on a tab (a backfill's Show, UX6).
  const wanted = useUiStore((s) => s.settingsTab);
  const [took, setTook] = useState(0);
  if (wanted !== null && wanted.seq !== took) {
    setTook(wanted.seq);
    const id = TABS.find(([each]) => each === wanted.tab)?.[0];
    if (id !== undefined) setTab(id);
  }
  const { shown, attrs, key } = usePresence(open ? true : null);
  if (shown === null) return null;
  const theme = readChartTheme();

  return (
    <ModalShell
      key={key}
      title="Settings"
      attrs={attrs}
      guide={
        tab === 'data'
          ? 'guide-data#backups'
          : tab === 'about'
            ? 'guide-chart#about'
            : 'guide-chart#chart-settings'
      }
      className={styles.dialog}
      onClose={() => {
        closeModal('settings');
      }}
    >
      <div className={styles.tabs} role="tablist" aria-label="Settings sections">
        {TABS.map(([id, name]) => (
          <button
            key={id}
            type="button"
            role="tab"
            id={`settings-tab-${id}`}
            aria-selected={tab === id}
            aria-controls="settings-panel"
            className={styles.tab}
            onClick={() => {
              setTab(id);
            }}
          >
            {name}
          </button>
        ))}
      </div>
      <div
        className={styles.body}
        id="settings-panel"
        role="tabpanel"
        aria-labelledby={`settings-tab-${tab}`}
      >
        {tab === 'appearance' ? (
          <AppearanceSettings />
        ) : tab === 'data' ? (
          <DataSettings />
        ) : tab === 'about' ? (
          <AboutSettings />
        ) : (
          <>
            <div className={`${panel.field} ${styles.wide}`}>
              <label htmlFor="settings-zone" className={panel.label}>
                Time zone
              </label>
              <select
                id="settings-zone"
                className={panel.control}
                value={settings.timeZone}
                onChange={(event) => {
                  const zone = TIME_ZONES.find((z) => z === event.target.value);
                  if (zone !== undefined) settings.set({ timeZone: zone });
                }}
              >
                {TIME_ZONES.map((zone) => (
                  <option key={zone} value={zone}>
                    {zoneLabel(zone)}
                  </option>
                ))}
              </select>
            </div>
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
        )}
      </div>
    </ModalShell>
  );
}
