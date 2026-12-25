import f from '../components/ForecastPanel.module.css';
import styles from './Agents.module.css';

/** What the stop rule does (BT4, ADR 0265), wherever it is chosen or added. */
export const STOP_RULE_TEXT =
  'Checked at each session’s end, from 60 sessions on. Paused, what it had decided still fills at the next open; from then on it only sells, until you resume it. A rule that is set cannot be removed.';

/** The stop rule of a new account: on at first, chosen before it opens. */
export function StopRuleField({ on, onChange }: { on: boolean; onChange: (on: boolean) => void }) {
  return (
    <div className={styles.formField}>
      <label className={f.check}>
        <input
          type="checkbox"
          checked={on}
          onChange={(e) => {
            onChange(e.target.checked);
          }}
        />
        Pause it when its record falls below its expected band
      </label>
      <span className={styles.muted}>{STOP_RULE_TEXT}</span>
    </div>
  );
}
