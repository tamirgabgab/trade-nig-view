import type { Schemas } from '../api/client.ts';
import type { FollowUpPlan } from '../store/notificationSettings.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './WatcherDialog.module.css';

type Level = Schemas['Level'];
type Exit = FollowUpPlan['exit'];

const EXITS: readonly (readonly [Exit, string])[] = [
  ['none', 'None'],
  ['rule_false', 'When the rule turns false'],
  ['expression', 'An expression turns true'],
];

/**
 * A shadow trade's plan (NT4, ADR 0167): its side, its horizon in bars or sessions, an optional
 * stop and target (% of the entry or ATR multiples), a rows watcher's exit condition and the
 * benchmark. A strategy watcher's side and exits come from its file.
 */
export function PlanFields({
  plan,
  onChange,
  exits = ['none'],
  states = false,
  strategy = false,
}: {
  plan: FollowUpPlan;
  onChange: (plan: FollowUpPlan) => void;
  /** The exit conditions offered (a rows watcher's; others have none). */
  exits?: readonly Exit[];
  /** The rule is a state machine (LK14). */
  states?: boolean;
  strategy?: boolean;
}) {
  const set = (patch: Partial<FollowUpPlan>) => {
    onChange({ ...plan, ...patch });
  };
  const level = (key: 'stop' | 'target', name: string) => {
    const now: Level | null | undefined = plan[key];
    return (
      <>
        <label>
          {name}
          <select
            aria-label={`Follow-up ${name.toLowerCase()}`}
            className={panel.control}
            value={now?.kind ?? ''}
            onChange={(e) => {
              const kind = e.target.value;
              set({
                [key]:
                  kind === 'percent' || kind === 'atr' ? { kind, value: now?.value ?? 2 } : null,
              });
            }}
          >
            <option value="">None</option>
            <option value="percent">% of the entry</option>
            <option value="atr">ATR multiples</option>
          </select>
        </label>
        {now != null && (
          <NumberField
            label={`Follow-up ${name.toLowerCase()} distance`}
            text={`${name} distance`}
            unit={now.kind === 'percent' ? '%' : '× ATR'}
            value={now.value}
            above={0}
            max={1000}
            step={0.5}
            onCommit={(value) => {
              set({ [key]: { kind: now.kind, value } });
            }}
          />
        )}
      </>
    );
  };

  return (
    <>
      <div className={styles.row}>
        {!strategy && (
          <label>
            Side
            <select
              aria-label="Follow-up side"
              className={panel.control}
              value={plan.side}
              onChange={(e) => {
                set({ side: e.target.value === 'short' ? 'short' : 'long' });
              }}
            >
              <option value="long">Long</option>
              <option value="short">Short</option>
            </select>
          </label>
        )}
        <NumberField
          label="Follow-up horizon"
          text="Horizon"
          value={plan.horizon}
          min={1}
          max={1000}
          step={1}
          onCommit={(v) => {
            set({ horizon: Math.round(v) });
          }}
        />
        <label>
          Counted in
          <select
            aria-label="Follow-up horizon unit"
            className={panel.control}
            value={plan.by_days ? 'sessions' : 'bars'}
            onChange={(e) => {
              set({ by_days: e.target.value === 'sessions' });
            }}
          >
            <option value="bars">Bars</option>
            <option value="sessions">Sessions</option>
          </select>
        </label>
        <label>
          Benchmark
          <input
            aria-label="Follow-up benchmark"
            className={panel.control}
            value={plan.benchmark ?? ''}
            maxLength={20}
            placeholder="The market’s"
            onChange={(e) => {
              const v = e.target.value.trim().toUpperCase();
              set({ benchmark: v === '' ? null : v });
            }}
          />
        </label>
      </div>
      {!strategy && (
        <div className={styles.row}>
          {level('stop', 'Stop')}
          {level('target', 'Target')}
          {exits.length > 1 && (
            <label>
              Exit condition
              <select
                aria-label="Follow-up exit condition"
                className={panel.control}
                value={plan.exit}
                onChange={(e) => {
                  const exit = EXITS.find(([k]) => k === e.target.value)?.[0] ?? 'none';
                  set({ exit, exit_expr: exit === 'expression' ? (plan.exit_expr ?? '') : null });
                }}
              >
                {EXITS.filter(([k]) => exits.includes(k)).map(([k, name]) => (
                  <option key={k} value={k}>
                    {k === 'rule_false' && states ? 'When it is in no state that rings' : name}
                  </option>
                ))}
              </select>
            </label>
          )}
          {plan.exit === 'expression' && (
            <label>
              Exit expression
              <input
                aria-label="Follow-up exit expression"
                className={panel.control}
                value={plan.exit_expr ?? ''}
                maxLength={500}
                placeholder="close < sma(20)"
                onChange={(e) => {
                  set({ exit_expr: e.target.value });
                }}
              />
            </label>
          )}
        </div>
      )}
    </>
  );
}
