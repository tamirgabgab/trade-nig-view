import { useSettingsStore } from '../store/settingsStore.ts';
import type { FollowUpPlan } from '../store/notificationSettings.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { PlanFields } from './PlanFields.tsx';
import styles from './WatcherDialog.module.css';

type Mode = 'default' | 'own' | 'off';

/**
 * An alert's follow-up (NT4, ADR 0167): a paper shadow trade for each firing. A watcher follows
 * Settings › Notifications' plan unless it has its own or is off; a price or indicator alert has
 * none unless it is given one. `null` is "not given" (the body leaves it out).
 */
export function FollowUpFields({
  value,
  onChange,
  watcher = false,
  rows = false,
  states = false,
  strategy = false,
}: {
  value: FollowUpPlan | null;
  onChange: (plan: FollowUpPlan | null) => void;
  watcher?: boolean;
  /** A rows watcher or a state machine: its rule turning false, or an expression, can end the
   *  trade. */
  rows?: boolean;
  /** A state machine: its rule is false in the states that do not ring. */
  states?: boolean;
  strategy?: boolean;
}) {
  const defaults = useSettingsStore((s) => s.notifications.follow_up.plan);
  const mode: Mode = value === null ? (watcher ? 'default' : 'off') : value.on ? 'own' : 'off';
  // Only a rows watcher can end on its rule or an expression: the others drop both.
  const own = rows
    ? { ...defaults, on: true }
    : { ...defaults, on: true, exit: 'none' as const, exit_expr: null };
  return (
    <fieldset className={styles.followUp}>
      <legend>Follow-up</legend>
      <div className={styles.row}>
        <label>
          Shadow trade
          <select
            aria-label="Follow-up"
            className={panel.control}
            value={mode}
            onChange={(e) => {
              const next = e.target.value as Mode;
              // Off: a watcher says so (else Settings' plan); an alert just has none.
              const off = watcher ? { ...own, on: false } : null;
              onChange(next === 'own' ? own : next === 'off' ? off : null);
            }}
          >
            {watcher && <option value="default">Settings’ plan</option>}
            <option value="own">Its own plan</option>
            <option value="off">None</option>
          </select>
        </label>
      </div>
      {mode === 'own' && value !== null && (
        <PlanFields
          plan={value}
          onChange={onChange}
          exits={rows ? ['none', 'rule_false', 'expression'] : ['none']}
          states={states}
          strategy={strategy}
        />
      )}
      <p className={panel.hint}>
        Paper only: each firing is followed as one unit from the next bar’s open
        {watcher ? '' : ' (a price alert: the next trade)'}, with the commission and the spread, to
        its stop, target, horizon or exit; check-ins go to Telegram (Settings › Notifications).
      </p>
    </fieldset>
  );
}
