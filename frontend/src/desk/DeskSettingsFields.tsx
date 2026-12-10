import panel from '../components/IndicatorSettingsPanel.module.css';
import styles from '../components/SettingsDialog.module.css';
import type { DeskKnobs } from './deskSettings.ts';
import { STEP_ORDER, STEP_TITLES } from './deskSteps.ts';

/**
 * Settings › Day trading › Desk (DT14, ADR 0135): what the Desk tab's Record decision asks for
 * (the Size & check tab asks for neither), and which of its steps show.
 */
export function DeskSettingsFields({
  desk,
  edit,
}: {
  desk: DeskKnobs;
  edit: (change: Partial<DeskKnobs>) => void;
}) {
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Desk</legend>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={desk.require_history}
          onChange={(event) => {
            edit({ require_history: event.target.checked });
          }}
        />
        Require a History Run before a decision
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={desk.no_entered_on_block}
          onChange={(event) => {
            edit({ no_entered_on_block: event.target.checked });
          }}
        />
        No “entered” on a BLOCK
      </label>
      <p className={styles.hint}>
        Only on the Desk tab: with both off it records as the Size &amp; check tab does. A decision
        recorded from either place is the same record.
      </p>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Desk steps shown</legend>
        {STEP_ORDER.map((id) => (
          <label key={id} className={panel.check}>
            <input
              type="checkbox"
              checked={!desk.hidden.includes(id)}
              onChange={(event) => {
                edit({
                  hidden: STEP_ORDER.filter((s) =>
                    s === id ? !event.target.checked : desk.hidden.includes(s),
                  ),
                });
              }}
            />
            {STEP_TITLES[id]}
          </label>
        ))}
        <p className={styles.hint}>A hidden step is not shown and not counted as skipped.</p>
      </fieldset>
    </fieldset>
  );
}
