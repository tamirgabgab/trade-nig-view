import type { RiskDefaults } from '../api/settings.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { askFirst } from './askFirst.ts';
import { Button } from './Button.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { RISK_LEVELS } from './riskView.ts';
import { format } from './formatNumber.ts';
import styles from './SettingsDialog.module.css';

/**
 * Settings › My defaults (DEF0, ADR 0119): what was saved with a form's "Save as my default", to
 * read, edit or delete; a form opens on these instead of the app's own.
 */
export function MyDefaultsSettings() {
  const risk = useMyDefaults((s) => s.risk);
  const save = useMyDefaults((s) => s.save);
  const showToast = useUiStore((s) => s.showToast);

  if (risk === null) {
    return (
      <p className={styles.hint}>
        Nothing saved yet. On a form (the Risk tab first), set the fields and click Save as my
        default: it opens that way next time, and the values are listed here.
      </p>
    );
  }
  const edit = (change: Partial<RiskDefaults>) => {
    save('risk', { ...risk, ...change });
  };
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Risk tab</legend>
      <NumberField
        label="Position"
        kind="money"
        value={risk.position}
        above={0}
        max={1e12}
        step={1000}
        inline
        onCommit={(position) => {
          edit({ position });
        }}
      />
      <div className={`${panel.field} ${styles.wide}`}>
        <label htmlFor="mine-risk-side" className={panel.label}>
          Side
        </label>
        <select
          id="mine-risk-side"
          className={panel.control}
          value={risk.side}
          onChange={(event) => {
            edit({ side: event.target.value === 'short' ? 'short' : 'long' });
          }}
        >
          <option value="long">Long (a fall)</option>
          <option value="short">Short (a rise)</option>
        </select>
      </div>
      <div className={`${panel.field} ${styles.wide}`}>
        <label htmlFor="mine-risk-level" className={panel.label}>
          Confidence
        </label>
        <select
          id="mine-risk-level"
          className={panel.control}
          value={risk.level}
          onChange={(event) => {
            edit({ level: Number(event.target.value) });
          }}
        >
          {RISK_LEVELS.map((l) => (
            <option key={l} value={l}>
              {format(l, 'fraction')}
            </option>
          ))}
        </select>
      </div>
      <Button
        variant="danger"
        aria-label="Delete my default: Risk tab"
        onClick={() => {
          askFirst({
            title: 'Delete my default for the Risk tab?',
            message: 'Undo in the next message puts it back.',
            confirmLabel: 'Delete my default',
            run: () => {
              save('risk', null);
              showToast('Deleted my default: Risk tab.', () => {
                save('risk', risk);
              });
            },
          });
        }}
      >
        Delete
      </Button>
    </fieldset>
  );
}
