import { useState } from 'react';

import { INTERVALS } from '../api/bars.ts';
import { useSymbols } from '../api/market.ts';
import { PAGE_TABS } from '../routes.ts';
import {
  CONFIRMS,
  TOAST_SECONDS,
  type GeneralSettings as General,
  type Notify,
  type Sounds,
  START_VIEWS,
  type StartView,
} from '../store/generalSettings.ts';
import { playSound, type SoundEvent } from '../store/notify.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Button } from './Button.tsx';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { RailSettings } from './RailSettings.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';
import { searchSymbols } from './symbolSearch.ts';

const VIEW_NAMES: Record<StartView, string> = {
  chart: 'Chart',
  markets: 'Markets',
  research: 'Sectors',
  planner: 'Planner',
  agents: 'Agents',
  board: 'Watch board',
  today: 'Today',
  last: 'Last view',
};
const TAB_PAGES = [
  ['research', 'Sectors opens on'],
  ['planner', 'Planner opens on'],
  ['agents', 'Agents opens on'],
] as const;
const CONFIRM_NAMES: Record<General['confirm'], string> = {
  never: 'Never (Undo only)',
  bulk: 'Bulk removals only',
  always: 'Always (single removals, resets and loads too)',
};
const TOASTS = [...TOAST_SECONDS.map(String), 'closed'];
const TOAST_NAMES = Object.fromEntries(
  TOASTS.map((t) => [t, t === 'closed' ? 'Until closed' : `${format(Number(t), 'count')} seconds`]),
);
const SOUND_NAMES: Record<SoundEvent, string> = {
  alert: 'Alert fired',
  run: 'Long run finished',
  board: 'New recommendations',
};
const NOTIFY_NAMES: Record<keyof Notify, string> = {
  alerts: 'Alerts',
  accounts: 'Paper accounts',
  board: 'New recommendations',
  runs: 'Long runs finished',
};

const permissionNow = (): NotificationPermission | 'unsupported' =>
  'Notification' in window ? Notification.permission : 'unsupported';

/**
 * Settings › General (DEF3, ADR 0123): where the app opens, the start-up chart, when to confirm,
 * how long messages stay, the sounds, the browser notifications and the rail's buttons (UT2). Every
 * change applies at once.
 */
export function GeneralSettings() {
  const general = useSettingsStore((s) => s.general);
  const setAll = useSettingsStore((s) => s.set);
  const set = (patch: Partial<General>) => {
    setAll({ general: { ...general, ...patch } });
  };
  const symbols = useSymbols().data ?? [];
  const shown = () =>
    symbols.find((s) => s.symbol === general.startSymbol)?.display ?? general.startSymbol;
  const [typed, setTyped] = useState(shown);
  const known = (text: string) => {
    const t = text.trim().toUpperCase();
    return symbols.find((s) => s.symbol === t || s.display.toUpperCase() === t);
  };
  const matches = searchSymbols(symbols, typed)
    .flatMap((g) => g.symbols)
    .slice(0, 20);
  const [permission, setPermission] = useState(permissionNow);
  const sound = (patch: Partial<Sounds>) => {
    set({ sounds: { ...general.sounds, ...patch } });
  };

  return (
    <>
      <SettingChoice
        id="general-view"
        label="Start-up view"
        value={general.startView}
        all={START_VIEWS}
        names={VIEW_NAMES}
        onChange={(startView) => {
          set({ startView });
        }}
      />
      {TAB_PAGES.map(([view, label]) => (
        <SettingChoice
          key={view}
          id={`general-tab-${view}`}
          label={label}
          value={general.startTabs[view]}
          all={[...PAGE_TABS[view].map(([id]) => id), 'last']}
          names={Object.fromEntries([...PAGE_TABS[view], ['last', 'Last tab']])}
          onChange={(tab) => {
            set({ startTabs: { ...general.startTabs, [view]: tab } });
          }}
        />
      ))}
      <p className={styles.hint}>An address or a link always opens its own place.</p>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={general.agentsNewest}
          onChange={(event) => {
            set({ agentsNewest: event.target.checked });
          }}
        />
        Agents opens on the newest model’s profile
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={general.restoreSession}
          onChange={(event) => {
            set({ restoreSession: event.target.checked });
          }}
        />
        Restore the last session (symbols, intervals, grid)
      </label>
      <div className={`${panel.field} ${styles.wide}`}>
        <label htmlFor="general-symbol" className={panel.label}>
          Start-up symbol
        </label>
        <input
          id="general-symbol"
          className={panel.control}
          list="general-symbols"
          autoComplete="off"
          value={typed}
          aria-invalid={symbols.length > 0 && known(typed) === undefined}
          aria-describedby="general-symbol-hint"
          onChange={(event) => {
            setTyped(event.target.value);
            const info = known(event.target.value);
            if (info !== undefined) set({ startSymbol: info.symbol });
          }}
          onBlur={() => {
            setTyped(shown());
          }}
        />
        <datalist id="general-symbols">
          {matches.map((s) => (
            <option key={s.symbol} value={s.display}>
              {s.name}
            </option>
          ))}
        </datalist>
      </div>
      <p id="general-symbol-hint" className={styles.hint}>
        {general.restoreSession
          ? 'Shown when the last session’s symbol no longer exists.'
          : 'Each start opens one chart on it.'}{' '}
        Only a known symbol is kept.
      </p>
      <SettingChoice
        id="general-interval"
        label="Start-up interval"
        value={general.startInterval}
        all={INTERVALS}
        onChange={(startInterval) => {
          set({ startInterval });
        }}
      />
      <SettingChoice
        id="general-confirm"
        label="Ask before"
        value={general.confirm}
        all={CONFIRMS}
        names={CONFIRM_NAMES}
        onChange={(confirm) => {
          set({ confirm });
        }}
      />
      <p className={styles.hint}>Permanent deletes always ask.</p>
      <SettingChoice
        id="general-toast"
        label="Messages stay"
        value={general.toastSeconds === null ? 'closed' : String(general.toastSeconds)}
        all={TOASTS}
        names={TOAST_NAMES}
        onChange={(t) => {
          set({ toastSeconds: TOAST_SECONDS.find((s) => String(s) === t) ?? null });
        }}
      />
      <p className={styles.hint}>A message with Undo or Show stays at least 5 seconds.</p>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Sounds</legend>
        {(Object.keys(SOUND_NAMES) as SoundEvent[]).map((event) => (
          <label key={event} className={panel.check}>
            <input
              type="checkbox"
              checked={general.sounds[event]}
              onChange={(e) => {
                sound({ [event]: e.target.checked });
              }}
            />
            {SOUND_NAMES[event]}
          </label>
        ))}
        <label className={`${styles.range} ${styles.rangeWide}`}>
          Volume
          <input
            type="range"
            min={0}
            max={100}
            step={5}
            value={general.sounds.volume}
            onChange={(event) => {
              sound({ volume: Number(event.target.value) });
            }}
          />
          <span>{format(general.sounds.volume, 'count')}%</span>
        </label>
        <Button
          size="sm"
          onClick={() => {
            playSound('alert', general.sounds.volume);
          }}
        >
          Test sound
        </Button>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Browser notifications (while ChartLab is hidden)</legend>
        {(Object.keys(NOTIFY_NAMES) as (keyof Notify)[]).map((kind) => (
          <label key={kind} className={panel.check}>
            <input
              type="checkbox"
              checked={general.notify[kind]}
              onChange={(event) => {
                set({ notify: { ...general.notify, [kind]: event.target.checked } });
              }}
            />
            {NOTIFY_NAMES[kind]}
          </label>
        ))}
        {permission === 'default' && (
          <Button
            size="sm"
            onClick={() => {
              void Notification.requestPermission().then(setPermission);
            }}
          >
            Allow notifications
          </Button>
        )}
        {permission === 'denied' && (
          <p className={styles.hint}>
            This browser blocks ChartLab’s notifications: allow them in the site’s settings (the
            icon left of the address). The switches stay as set.
          </p>
        )}
        {permission === 'unsupported' && (
          <p className={styles.hint}>This browser has no notifications.</p>
        )}
      </fieldset>
      <RailSettings />
    </>
  );
}
