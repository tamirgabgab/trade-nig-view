import { usePrivacy } from '../api/privacy.ts';
import { LOG_LEVELS } from '../store/privacySettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

const LEVELS = ['env', ...LOG_LEVELS] as const;

/**
 * Settings › Keys & privacy (DEF11, ADR 0141): each key set or not with the command that sets it
 * (a key lives only in `.env` and never reaches this screen), where the backend sends what, and
 * the log level (at once), and the switch that lets Claude read the real portfolio (XY16).
 */
export function PrivacySettings() {
  const privacy = usePrivacy();
  const privacySettings = useSettingsStore((s) => s.privacy);
  const level = privacySettings.log_level;
  const set = useSettingsStore((s) => s.set);
  const p = privacy.data;
  if (p === undefined) {
    return (
      <p className={styles.hint} role="status">
        {privacy.isError ? 'Could not read the keys’ status.' : 'Reading the keys…'}
      </p>
    );
  }
  const keyName = (id: string | null) => p.keys.find((k) => k.id === id)?.name ?? 'None';

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Keys</legend>
        <p className={styles.hint}>
          Keys live only in the .env file on this computer: this screen shows whether each one is
          set, never the key.
        </p>
        <ul className={styles.facts} aria-label="Keys">
          {p.keys.map((k) => (
            <li key={k.id}>
              <strong>{k.name}</strong>
              <span>{k.set ? 'Set' : 'Not set'}</span>
              <span className={styles.hint}>
                {k.used_for}. {k.set ? 'In .env as ' : 'To set it: '}
                <code>{k.set ? k.env.join(', ') : k.command}</code>
              </span>
            </li>
          ))}
        </ul>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>What leaves the machine</legend>
        <p className={styles.hint}>
          Everything else stays on this computer, but for what a phone you paired reads (Phone).
          Nothing is sent to ChartLab’s authors.
        </p>
        <ul className={styles.facts} aria-label="What leaves the machine">
          {p.destinations.map((d) => (
            <li key={d.host}>
              <strong>{d.name}</strong>
              <code>{d.host}</code>
              <span>Sends: {d.sends}.</span>
              <span className={styles.hint}>
                When: {d.when}. Key: {keyName(d.key)}.
              </span>
            </li>
          ))}
        </ul>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Claude and the real portfolio</legend>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={privacySettings.portfolio_tools}
            onChange={(event) => {
              set({ privacy: { ...privacySettings, portfolio_tools: event.target.checked } });
            }}
          />
          Let Claude read my real portfolio
        </label>
        <p className={styles.hint}>
          Off: the chat and the MCP server have no tool of the portfolio, and its tools&apos;
          answers earlier in a conversation are withheld from its next turns (what Claude wrote from
          them stays: start a new conversation); the skills never read it. On: they can read the
          accounts, holdings, transactions (without your notes), value, allocation, risk, income and
          tax, and compute a rebalancing plan; they change nothing and trade nothing. What they read
          goes to Anthropic with your question. Claude Desktop reads its tools when it connects:
          restart it after turning this on.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Log</legend>
        <SettingChoice
          id="log-level"
          label="Log level"
          value={level ?? 'env'}
          all={LEVELS}
          names={{ env: `As .env says (${p.env_log_level})` }}
          onChange={(next) => {
            set({ privacy: { ...privacySettings, log_level: next === 'env' ? null : next } });
          }}
        />
        <p className={styles.hint}>Applies at once. The log never holds a key, at any level.</p>
      </fieldset>
    </>
  );
}
