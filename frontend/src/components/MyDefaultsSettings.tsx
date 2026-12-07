import type { RiskDefaults } from '../api/settings.ts';
import type { SetupDefaults } from '../api/setupHistory.ts';
import { useMyDefaults, type TradePlanDefaults } from '../store/myDefaultsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { askFirst } from './askFirst.ts';
import { Button } from './Button.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { VAR_LEVEL_CHOICES } from '../store/calcSettings.ts';
import { SETUPS, SPREADS } from './setupHistoryView.ts';
import { RULES, type ExitDefaults } from './exitRulesView.ts';
import { format } from './formatNumber.ts';
import styles from './SettingsDialog.module.css';

/**
 * Settings › My defaults (DEF0, ADR 0119): what was saved with a form's "Save as my default", to
 * read, edit or delete; a form opens on these instead of the app's own.
 */
export function MyDefaultsSettings() {
  const risk = useMyDefaults((s) => s.risk);
  const setup = useMyDefaults((s) => s.setup_history);
  const exits = useMyDefaults((s) => s.exits);
  const plan = useMyDefaults((s) => s.trade_plan);

  if (risk === null && setup === null && exits === null && plan === null) {
    return (
      <p className={styles.hint}>
        Nothing saved yet. On a form (the Risk tab first), set the fields and click Save as my
        default: it opens that way next time, and the values are listed here.
      </p>
    );
  }
  return (
    <>
      {risk !== null && <RiskEntry risk={risk} />}
      {setup !== null && <SetupHistoryEntry setup={setup} />}
      {exits !== null && <ExitsEntry exits={exits} />}
      {plan !== null && <TradePlanEntry plan={plan} />}
    </>
  );
}

/** The Trade plan's Account and Risk % (DEF6): what a new plan opens with. */
function TradePlanEntry({ plan }: { plan: TradePlanDefaults }) {
  const save = useMyDefaults((s) => s.save);
  const showToast = useUiStore((s) => s.showToast);
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Trade plan</legend>
      <NumberField
        label="Account"
        kind="money"
        value={plan.account}
        above={0}
        max={1e12}
        step={1000}
        inline
        onCommit={(account) => {
          save('trade_plan', { ...plan, account });
        }}
      />
      <NumberField
        label="Risk %"
        text="Risk"
        unit="%"
        value={plan.risk_pct}
        above={0}
        max={100}
        step={0.25}
        inline
        onCommit={(risk_pct) => {
          save('trade_plan', { ...plan, risk_pct });
        }}
      />
      <Button
        variant="danger"
        aria-label="Delete my default: Trade plan"
        onClick={() => {
          askFirst({
            title: 'Delete my default for the Trade plan?',
            message: 'Undo in the next message puts it back.',
            confirmLabel: 'Delete my default',
            run: () => {
              save('trade_plan', null);
              showToast('Deleted my default: Trade plan.', () => {
                save('trade_plan', plan);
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

function RiskEntry({ risk }: { risk: RiskDefaults }) {
  const save = useMyDefaults((s) => s.save);
  const showToast = useUiStore((s) => s.showToast);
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
          {VAR_LEVEL_CHOICES.map((l) => (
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

/** The Trade plan's History tab (DT1): its setup and costs. */
function SetupHistoryEntry({ setup }: { setup: SetupDefaults }) {
  const save = useMyDefaults((s) => s.save);
  const showToast = useUiStore((s) => s.showToast);
  const edit = (change: Partial<SetupDefaults>) => {
    save('setup_history', { ...setup, ...change });
  };
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Setup history</legend>
      <div className={`${panel.field} ${styles.wide}`}>
        <label htmlFor="mine-setup-kind" className={panel.label}>
          Setup
        </label>
        <select
          id="mine-setup-kind"
          className={panel.control}
          value={setup.setup}
          onChange={(event) => {
            const kind = SETUPS.find(([k]) => k === event.target.value)?.[0];
            if (kind !== undefined) edit({ setup: kind });
          }}
        >
          {SETUPS.map(([k, name]) => (
            <option key={k} value={k}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <NumberField
        label="Opening range (minutes)"
        kind="count"
        value={setup.minutes}
        min={1}
        max={390}
        step={5}
        inline
        onCommit={(minutes) => {
          edit({ minutes: Math.round(minutes) });
        }}
      />
      <NumberField
        label="Commission %"
        text="Commission"
        unit="%"
        value={setup.cost_pct}
        min={0}
        max={5}
        step={0.01}
        inline
        onCommit={(v) => {
          edit({ cost_pct: v });
        }}
      />
      <NumberField
        label="Slippage (bps)"
        text="Slippage"
        unit="bps"
        value={setup.slippage_bps}
        min={0}
        max={1000}
        step={1}
        inline
        onCommit={(v) => {
          edit({ slippage_bps: v });
        }}
      />
      <div className={`${panel.field} ${styles.wide}`}>
        <label htmlFor="mine-setup-spread" className={panel.label}>
          Spread
        </label>
        <select
          id="mine-setup-spread"
          className={panel.control}
          value={setup.spread}
          onChange={(event) => {
            const spread = SPREADS.find(([k]) => k === event.target.value)?.[0];
            if (spread !== undefined) edit({ spread });
          }}
        >
          {SPREADS.map(([k, name]) => (
            <option key={k} value={k}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <Button
        variant="danger"
        aria-label="Delete my default: Setup history"
        onClick={() => {
          save('setup_history', null);
          showToast('Deleted my default: Setup history.', () => {
            save('setup_history', setup);
          });
        }}
      >
        Delete
      </Button>
    </fieldset>
  );
}

/** The Trade plan's exit form (DT3): its stop rule and the % and ATR rules' numbers. */
function ExitsEntry({ exits }: { exits: ExitDefaults }) {
  const save = useMyDefaults((s) => s.save);
  const showToast = useUiStore((s) => s.showToast);
  const edit = (change: Partial<ExitDefaults>) => {
    save('exits', { ...exits, ...change });
  };
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Exit rules</legend>
      <div className={`${panel.field} ${styles.wide}`}>
        <label htmlFor="mine-exit-rule" className={panel.label}>
          Stop rule
        </label>
        <select
          id="mine-exit-rule"
          className={panel.control}
          value={exits.rule}
          onChange={(event) => {
            const rule = RULES.find(([k]) => k === event.target.value)?.[0];
            if (rule !== undefined) edit({ rule });
          }}
        >
          {RULES.map(([k, name]) => (
            <option key={k} value={k}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <NumberField
        label="Stop distance %"
        text="Stop distance"
        unit="%"
        value={exits.percent}
        above={0}
        max={50}
        step={0.25}
        inline
        onCommit={(percent) => {
          edit({ percent });
        }}
      />
      <NumberField
        label="K × ATR(14)"
        value={exits.k}
        above={0}
        max={20}
        step={0.5}
        inline
        onCommit={(k) => {
          edit({ k });
        }}
      />
      <Button
        variant="danger"
        aria-label="Delete my default: Exit rules"
        onClick={() => {
          save('exits', null);
          showToast('Deleted my default: Exit rules.', () => {
            save('exits', exits);
          });
        }}
      >
        Delete
      </Button>
    </fieldset>
  );
}
