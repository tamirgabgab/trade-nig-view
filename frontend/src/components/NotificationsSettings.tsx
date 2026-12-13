import { errorText } from '../api/client.ts';
import { useNotifyStatus, useSendTest, type NotifyStatus } from '../api/notify.ts';
import {
  ALERT_KINDS,
  CHANNELS,
  NOTIFICATION_RANGES,
  type NotificationSettings,
} from '../store/notificationSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Button } from './Button.tsx';
import { maskClock, parseClock } from './dateText.ts';
import { EventTime } from './EventTime.tsx';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { PatternField } from './PatternField.tsx';
import styles from './SettingsDialog.module.css';

const STATES: Record<NotifyStatus['state'], string> = {
  offline: 'Off: ChartLab runs with OFFLINE=1.',
  not_set_up: 'Not set up.',
  off: 'Set up, and off here.',
  error: 'Set up; the last message failed.',
  quiet: 'Set up; quiet hours now.',
  ok: 'Set up and sending.',
};

const readClock = (text: string) => {
  const t = parseClock(text);
  return t === null ? { problem: 'Not a time (HH:MM).' } : { value: t };
};

/**
 * Settings › Notifications (NT1, ADR 0162): Telegram's state with a test message, the quiet
 * hours, the day's cap, when an unsent message is stale, the "back up" and "alive" messages, and
 * each kind of alert's channels; the watchers' limits (NT2). The bot's token and chat id live
 * only in `.env`.
 */
export function NotificationsSettings() {
  const n = useSettingsStore((s) => s.notifications);
  const background = useSettingsStore((s) => s.agents.background_always);
  const setAll = useSettingsStore((s) => s.set);
  const status = useNotifyStatus();
  const test = useSendTest();
  const set = (patch: Partial<NotificationSettings>) => {
    setAll({ notifications: { ...n, ...patch } });
  };
  const check = (
    key: 'telegram' | 'quiet' | 'quiet_drop' | 'gap_message' | 'alive',
    text: string,
  ) => (
    <label className={panel.check}>
      <input
        type="checkbox"
        checked={n[key]}
        onChange={(event) => {
          set({ [key]: event.target.checked });
        }}
      />
      {text}
    </label>
  );
  const number = (key: keyof typeof NOTIFICATION_RANGES, label: string) => (
    <NumberField
      label={label}
      text={label}
      value={n[key]}
      min={NOTIFICATION_RANGES[key][0]}
      max={NOTIFICATION_RANGES[key][1]}
      step={1}
      onCommit={(v) => {
        set({ [key]: Math.round(v) });
      }}
    />
  );
  const clock = (key: 'quiet_from' | 'quiet_to' | 'alive_at' | 'research_at', label: string) => (
    <label className={panel.field}>
      <span className={panel.label}>{label}</span>
      <PatternField
        label={label}
        placeholder="HH:MM"
        mask={maskClock}
        parse={readClock}
        value={n[key]}
        onChange={(v) => {
          set({ [key]: v });
        }}
      />
    </label>
  );
  const s = status.data;

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Telegram</legend>
        <p className={styles.hint} role="status">
          {s === undefined
            ? status.isError
              ? 'Could not read Telegram’s state.'
              : 'Reading Telegram’s state…'
            : STATES[s.state]}
          {s?.last_sent != null && (
            <>
              {' '}
              Last message <EventTime time={s.last_sent} />.
            </>
          )}
        </p>
        {s?.last_error != null && <p className={styles.hint}>Last error: {s.last_error}</p>}
        {s !== undefined && (
          <p className={styles.hint}>
            Today {format(s.sent_today, 'count')} sent; waiting {format(s.pending, 'count')}, stale{' '}
            {format(s.stale, 'count')}, unconfirmed {format(s.unconfirmed, 'count')}, refused{' '}
            {format(s.failed, 'count')}.
          </p>
        )}
        {check('telegram', 'Send alerts to Telegram')}
        <div className={styles.actions}>
          <Button
            size="sm"
            disabled={s?.configured !== true || s.offline || test.isPending}
            onClick={() => {
              test.mutate();
            }}
          >
            Send a test message
          </Button>
        </div>
        {test.isSuccess && <p className={styles.hint}>Sent: look at your phone.</p>}
        {test.isError && <p className={styles.hint}>Not sent: {errorText(test.error)}</p>}
        <p className={styles.hint}>
          {s?.configured === true ? 'The bot is in .env. ' : 'To set the bot up: '}
          <code>.\scripts\telegram-setup.ps1</code>. Messages go while ChartLab’s backend runs:{' '}
          {background
            ? 'Settings › Agents keeps it running in the background, around the clock.'
            : 'turn on Background always in Settings › Agents to get them while ChartLab is closed.'}
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Quiet hours</legend>
        {check('quiet', 'Quiet hours')}
        <div className={styles.fields}>
          {clock('quiet_from', 'Quiet from')}
          {clock('quiet_to', 'Quiet to')}
        </div>
        {check('quiet_drop', 'Drop what rings in quiet hours')}
        <p className={styles.hint}>
          Times are Settings › Dates &amp; time’s zone. What rings in quiet hours goes as one
          summary when they end, unless it is dropped.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Limits</legend>
        <div className={styles.fields}>
          {number('daily_cap', 'Messages a day')}
          {number('stale_hours', 'Stale after (hours)')}
        </div>
        <p className={styles.hint}>
          At the day’s limit one message says so; the day’s other alerts are not sent (they stay in
          Alerts). A message not sent by its stale time is not sent (quiet hours are not counted).
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>ChartLab’s own messages</legend>
        {check('gap_message', 'Say when ChartLab is back after a gap')}
        <div className={styles.fields}>{number('gap_minutes', 'Gap of (minutes)')}</div>
        {check('alive', 'A daily “alive” message')}
        <div className={styles.fields}>{clock('alive_at', 'Alive message at')}</div>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Watchers</legend>
        <div className={styles.fields}>
          {number('watcher_cap', 'Watcher × symbol pairs')}
          {number('watcher_rearm_bars', 'Re-arm after (bars)')}
          {clock('research_at', 'Research check at')}
        </div>
        <p className={styles.hint}>
          A watcher over a watchlist or the universe counts one pair per symbol; a save over the
          limit is refused. A new watcher re-arms after this many bars without its rule. The
          research universe&apos;s watchers run once after each NYSE session, from this time in
          Settings › Dates &amp; time&apos;s zone, once its daily bars are in (not counted in the
          limit).
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Channels</legend>
        <table className={styles.numbers} aria-label="Channels">
          <thead>
            <tr>
              <th scope="col">Alert</th>
              {CHANNELS.map(([c, name]) => (
                <th key={c} scope="col">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ALERT_KINDS.map(([kind, name]) => (
              <tr key={kind}>
                <th scope="row">{name}</th>
                {CHANNELS.map(([c, channel]) => (
                  <td key={c}>
                    <input
                      type="checkbox"
                      aria-label={`${name}: ${channel}`}
                      checked={n.channels[kind][c]}
                      onChange={(event) => {
                        set({
                          channels: {
                            ...n.channels,
                            [kind]: { ...n.channels[kind], [c]: event.target.checked },
                          },
                        });
                      }}
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <p className={styles.hint}>
          App, Sound and Browser also need Settings › General’s own switches. A new alert’s Telegram
          switch starts from its kind’s.
        </p>
      </fieldset>
    </>
  );
}
