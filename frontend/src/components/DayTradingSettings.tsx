import { useState } from 'react';

import type { SetupKnobs } from '../api/setupHistory.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { NewsSettingsFields } from './NewsSettingsFields.tsx';
import { ProbabilitySettingsFields } from './ProbabilitySettingsFields.tsx';
import { DeskSettingsFields } from '../desk/DeskSettingsFields.tsx';
import { JournalSettingsFields } from './JournalSettingsFields.tsx';
import { JournalTagsFields } from './JournalTagsFields.tsx';
import { WhySettingsFields } from './WhySettingsFields.tsx';
import { HHMM, type ClockKnobs, type ExitKnobs } from './exitRulesView.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';
import { CheckSettingsFields } from './CheckSettingsFields.tsx';
import { ScanAlertSettingsFields } from './ScanAlertSettingsFields.tsx';
import { SizingSettingsFields } from './SizingSettingsFields.tsx';
import type { CheckKnobs, SizingKnobs } from './sizingView.ts';

/**
 * Settings › Day trading (DT1, ADR 0122): the knobs of the Trade plan's History tab. What a setup
 * is and what it costs belong to the tab (and its Save as my default); how the history is read
 * belongs here. The session clock (DT2) and the exit rules' checks (DT3, ADR 0124) follow, then
 * sizing (DT4), the pre-trade check (DT5, ADR 0126), the scan (DT6), the alerts (DT7, ADR 0127),
 * the news (DT8, ADR 0128), the probabilities (DT11, ADR 0130), what would change the decision
 * (DT12, ADR 0132), the decision journal (DT13, ADR 0133) and the desk (DT14, ADR 0135).
 */
export function DayTradingSettings() {
  const knobs = useSettingsStore((s) => s.setupHistory);
  const set = useSettingsStore((s) => s.set);
  const edit = (change: Partial<SetupKnobs>) => {
    set({ setupHistory: { ...knobs, ...change } });
  };
  const clock = useSettingsStore((s) => s.sessionClock);
  const exits = useSettingsStore((s) => s.exits);
  const editClock = (change: Partial<ClockKnobs>) => {
    set({ sessionClock: { ...clock, ...change } });
  };
  const editExits = (change: Partial<ExitKnobs>) => {
    set({ exits: { ...exits, ...change } });
  };
  const sizing = useSettingsStore((s) => s.sizing);
  const check = useSettingsStore((s) => s.check);
  const editSizing = (change: Partial<SizingKnobs>) => {
    set({ sizing: { ...sizing, ...change } });
  };
  const editCheck = (change: Partial<CheckKnobs>) => {
    set({ check: { ...check, ...change } });
  };
  const scan = useSettingsStore((s) => s.scan);
  const alerts = useSettingsStore((s) => s.alerts);
  const news = useSettingsStore((s) => s.news);
  const odds = useSettingsStore((s) => s.probabilities);
  const why = useSettingsStore((s) => s.why);
  const journal = useSettingsStore((s) => s.journal);
  const desk = useSettingsStore((s) => s.desk);
  const [typed, setTyped] = useState<string | null>(null);
  const time = typed ?? clock.flat_by_time;
  const bad = !HHMM.test(time);
  return (
    <>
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
          max={Math.min(50, knobs.far_points)}
          step={1}
          inline
          onCommit={(v) => {
            edit({ near_points: v });
          }}
        />
        <NumberField
          label="Well above or below (points)"
          value={knobs.far_points}
          min={knobs.near_points}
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
      {/* DT2: the same-time-of-day paths' window and each session's flat-by. */}
      <fieldset className={styles.group}>
        <legend className={panel.label}>Session clock</legend>
        <NumberField
          label="Same time of day, ± bars"
          kind="count"
          value={clock.k}
          min={0}
          max={20}
          step={1}
          inline
          onCommit={(v) => {
            editClock({ k: Math.round(v) });
          }}
        />
        <div className={`${panel.field} ${styles.wide}`}>
          <label htmlFor="settings-flat-by" className={panel.label}>
            Flat by
          </label>
          <select
            id="settings-flat-by"
            className={panel.control}
            value={clock.flat_by}
            onChange={(event) => {
              editClock({ flat_by: event.target.value === 'time' ? 'time' : 'close' });
            }}
          >
            <option value="close">The close (early closes too)</option>
            <option value="time">My time</option>
          </select>
        </div>
        {clock.flat_by === 'time' && (
          <div className={`${panel.field} ${styles.wide}`}>
            <label htmlFor="settings-flat-by-time" className={panel.label}>
              My flat-by time (exchange clock, HH:MM)
            </label>
            <input
              id="settings-flat-by-time"
              className={panel.control}
              inputMode="numeric"
              value={time}
              aria-invalid={bad}
              onChange={(event) => {
                setTyped(event.target.value);
              }}
              onBlur={() => {
                if (!bad) editClock({ flat_by_time: time });
                setTyped(null);
              }}
            />
          </div>
        )}
        <p className={styles.hint}>
          The Trade plan’s Same time of day reads past paths that started within this many bars of
          the entry’s place in its session, each closed at its session’s flat-by. My time is on the
          exchange’s clock (New York; UTC for coins), and an early close comes first. The History
          tab closes its firings there too.
        </p>
      </fieldset>
      {/* DT3: the target a stop rule offers and the checks of the exit rules. */}
      <fieldset className={styles.group}>
        <legend className={panel.label}>Exit rules</legend>
        <NumberField
          label="Target with a stop rule (R)"
          value={exits.target_r}
          above={0}
          max={20}
          step={0.5}
          inline
          onCommit={(v) => {
            editExits({ target_r: v });
          }}
        />
        <NumberField
          label="Stop beyond the winners' MAE, percentile"
          kind="count"
          value={exits.stop_mae_pct}
          min={50}
          max={99}
          step={5}
          inline
          onCommit={(v) => {
            editExits({ stop_mae_pct: v });
          }}
        />
        <NumberField
          label="Target at the firings' MFE, percentile"
          kind="count"
          value={exits.target_mfe_pct}
          min={5}
          max={95}
          step={5}
          inline
          onCommit={(v) => {
            editExits({ target_mfe_pct: v });
          }}
        />
        <NumberField
          label="Stop at least × the spread"
          value={exits.spread_multiple}
          min={0.5}
          max={20}
          step={0.5}
          inline
          onCommit={(v) => {
            editExits({ spread_multiple: v });
          }}
        />
        <p className={styles.hint}>
          A stop closer to the entry than this many spreads at that time of day is refused. The
          percentiles read the History tab’s last Run: in-sample, on the history its verdict reads.
        </p>
      </fieldset>
      <SizingSettingsFields sizing={sizing} edit={editSizing} />
      <CheckSettingsFields check={check} edit={editCheck} />
      <ScanAlertSettingsFields
        scan={scan}
        alerts={alerts}
        editScan={(change) => {
          set({ scan: { ...scan, ...change } });
        }}
        editAlerts={(change) => {
          set({ alerts: { ...alerts, ...change } });
        }}
      />
      <NewsSettingsFields
        news={news}
        edit={(change) => {
          set({ news: { ...news, ...change } });
        }}
      />
      <ProbabilitySettingsFields
        odds={odds}
        edit={(change) => {
          set({ probabilities: { ...odds, ...change } });
        }}
      />
      <WhySettingsFields
        why={why}
        edit={(change) => {
          set({ why: { ...why, ...change } });
        }}
      />
      <JournalSettingsFields
        journal={journal}
        edit={(change) => {
          set({ journal: { ...journal, ...change } });
        }}
      />
      <JournalTagsFields />
      <DeskSettingsFields
        desk={desk}
        edit={(change) => {
          set({ desk: { ...desk, ...change } });
        }}
      />
    </>
  );
}
