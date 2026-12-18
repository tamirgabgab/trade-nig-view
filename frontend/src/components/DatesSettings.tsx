import { TIME_ZONES, useSettingsStore, type TimeZoneSetting } from '../store/settingsStore.ts';
import { formatDay } from './calendar.ts';
import {
  CLOCKS,
  DATE_FORMATS,
  ICS_EVENT_MIN,
  SECONDS,
  WEEK_STARTS,
  type DateSettings,
} from './dateSettings.ts';
import { formatMonth } from './dateText.ts';
import { formatBarTime, formatClock, formatEventTime } from './formatClock.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

const ZONE_NAMES = Object.fromEntries(
  TIME_ZONES.map((zone) => [
    zone,
    zone === 'exchange' ? 'Exchange (the symbol’s own)' : zone.replace('_', ' '),
  ]),
) as Record<TimeZoneSetting, string>;

const FORMAT_NAMES: Record<DateSettings['format'], string> = {
  dmy: 'DD/MM/YYYY (20/11/2026)',
  iso: 'YYYY-MM-DD (2026-11-20)',
  mdy: 'MM/DD/YYYY (11/20/2026)',
  named: 'Month’s name (20 Nov 2026)',
};
const CLOCK_NAMES: Record<DateSettings['clock'], string> = {
  '24h': '24 hours (16:30)',
  '12h': '12 hours (4:30 PM)',
};
const WEEK_NAMES: Record<DateSettings['weekStart'], string> = {
  sunday: 'Sunday',
  monday: 'Monday',
};
const SECONDS_NAMES: Record<DateSettings['seconds'], string> = {
  clock: 'Clock, and events off the minute',
  everywhere: 'Clock and every event',
  none: 'Nowhere (second bars keep theirs)',
};

/** The preview's moment: Fri 20 Nov 2026 14:30:05 UTC; its event happened 3 minutes before. */
const SAMPLE = Date.UTC(2026, 10, 20, 14, 30, 5) / 1000;

/** Settings › Dates & time (DEF2, ADR 0121): how every date and time is written, with a preview. */
export function DatesSettings() {
  const settings = useSettingsStore();
  const zone = useDisplayTimeZone();
  const d = settings.dates;
  const set = (patch: Partial<DateSettings>) => {
    settings.set({ dates: { ...d, ...patch } });
  };
  const preview: readonly (readonly [string, string])[] = [
    ['Day', formatDay('2026-11-20')],
    ['Month', formatMonth('2026-11')],
    ['Bar', formatBarTime(SAMPLE - 5, zone)],
    ['Bar, with its day', formatBarTime(SAMPLE - 5, zone, true)],
    ['Event', formatEventTime(SAMPLE - 180, zone, SAMPLE)],
    ['Clock', formatClock(new Date(SAMPLE * 1000), zone)],
  ];

  return (
    <>
      <table className={styles.numbers} aria-label="Date preview">
        <caption className={panel.label}>Preview</caption>
        <tbody>
          {preview.map(([name, text]) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              <td>{text}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <SettingChoice
        id={'dates-format'}
        label={'Date format'}
        value={d.format}
        all={DATE_FORMATS}
        names={FORMAT_NAMES}
        onChange={(format) => {
          set({ format });
        }}
      />
      <SettingChoice
        id={'dates-clock'}
        label={'Clock'}
        value={d.clock}
        all={CLOCKS}
        names={CLOCK_NAMES}
        onChange={(clock) => {
          set({ clock });
        }}
      />
      <SettingChoice
        id={'dates-week'}
        label={'Week starts on'}
        value={d.weekStart}
        all={WEEK_STARTS}
        names={WEEK_NAMES}
        onChange={(weekStart) => {
          set({ weekStart });
        }}
      />
      <SettingChoice
        id={'dates-seconds'}
        label={'Seconds'}
        value={d.seconds}
        all={SECONDS}
        names={SECONDS_NAMES}
        onChange={(seconds) => {
          set({ seconds });
        }}
      />
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={d.relative}
          onChange={(event) => {
            set({ relative: event.target.checked });
          }}
        />
        Relative times on events (3 min ago, up to a week)
      </label>
      <SettingChoice
        id="settings-zone"
        label="Time zone"
        value={settings.timeZone}
        all={TIME_ZONES}
        names={ZONE_NAMES}
        onChange={(timeZone) => {
          settings.set({ timeZone });
        }}
      />
      <NumberField
        label="Calendar export: a timed event lasts (minutes)"
        text="A timed event in the calendar export lasts"
        unit="min"
        kind="count"
        value={d.icsEventMin}
        min={ICS_EVENT_MIN[0]}
        max={ICS_EVENT_MIN[1]}
        step={5}
        onCommit={(v) => {
          set({ icsEventMin: Math.round(v) });
        }}
      />
    </>
  );
}
