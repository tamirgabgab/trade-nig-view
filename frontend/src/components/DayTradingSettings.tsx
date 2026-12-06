import type { SetupKnobs } from '../api/setupHistory.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';

/**
 * Settings › Day trading (DT1, ADR 0121): the knobs of the Trade plan's History tab. What a setup
 * is and what it costs belong to the tab (and its Save as my default); how the history is read
 * belongs here.
 */
export function DayTradingSettings() {
  const knobs = useSettingsStore((s) => s.setupHistory);
  const set = useSettingsStore((s) => s.set);
  const edit = (change: Partial<SetupKnobs>) => {
    set({ setupHistory: { ...knobs, ...change } });
  };
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Setup history</legend>
      <NumberField
        label="Interval confidence %"
        text="Interval confidence"
        unit="%"
        value={knobs.confidence * 100}
        min={80}
        max={99.9999}
        step={0.5}
        inline
        onCommit={(v) => {
          edit({ confidence: v / 100 });
        }}
      />
      <NumberField
        label="Recent window, intraday (days)"
        kind="count"
        value={knobs.recent_days_intraday}
        min={5}
        max={3650}
        step={5}
        inline
        onCommit={(v) => {
          edit({ recent_days_intraday: Math.round(v) });
        }}
      />
      <NumberField
        label="Recent window, daily (days)"
        kind="count"
        value={knobs.recent_days_daily}
        min={30}
        max={7300}
        step={30}
        inline
        onCommit={(v) => {
          edit({ recent_days_daily: Math.round(v) });
        }}
      />
      <NumberField
        label="Near the break-even (points)"
        value={knobs.near_points}
        min={0}
        max={Math.min(50, knobs.far_points - 0.5)}
        step={1}
        inline
        onCommit={(v) => {
          edit({ near_points: v });
        }}
      />
      <NumberField
        label="Well above or below (points)"
        value={knobs.far_points}
        min={knobs.near_points + 0.5}
        max={100}
        step={1}
        inline
        onCommit={(v) => {
          edit({ far_points: v });
        }}
      />
      <NumberField
        label="Firings a cell needs"
        kind="count"
        value={knobs.min_cell}
        min={1}
        max={1000}
        step={5}
        inline
        onCommit={(v) => {
          edit({ min_cell: Math.round(v) });
        }}
      />
      <NumberField
        label="Warn when neither exceeds %"
        text="Warn when neither exceeds"
        unit="%"
        value={knobs.neither_warn * 100}
        min={0}
        max={100}
        step={5}
        inline
        onCommit={(v) => {
          edit({ neither_warn: v / 100 });
        }}
      />
      <p className={styles.hint}>
        The interval is widened by the number of configurations tried on the symbol (Šidák), so
        trying many setups does not make one look better by chance.
      </p>
    </fieldset>
  );
}
