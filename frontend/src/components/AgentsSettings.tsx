import { useState } from 'react';

import { PROFILE_IDS, type ProfileId } from '../api/strategies.ts';
import { LimitsFields } from '../agents/LimitsFields.tsx';
import { AGENT_RANGES, DEFAULT_LIMITS, POLL_CHOICES, type Agents } from '../store/agentSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

const PROFILE_NAMES: Record<ProfileId, string> = {
  day: 'Day',
  swing: 'Swing',
  position: 'Position',
  long_term: 'Long-term',
};
const POLLS = POLL_CHOICES.map(String) as readonly `${(typeof POLL_CHOICES)[number]}`[];
const WHOLE = new Set<keyof Agents>(['recommendations', 'background_hours', 'min_events']);
const HOURS = Array.from({ length: 24 }, (_, h) => String(h));
const HOUR_NAMES = Object.fromEntries(HOURS.map((h) => [h, `${h.padStart(2, '0')}:00`]));

/**
 * Settings › Agents (DEF7, ADR 0134): what a new account, a new board and the paper service start
 * with. An account already started keeps its own; a board made before keeps its numbers.
 */
export function AgentsSettings() {
  const a = useSettingsStore((s) => s.agents);
  const setAll = useSettingsStore((s) => s.set);
  const [profile, setProfile] = useState<ProfileId>('position');
  const set = (patch: Partial<Agents>) => {
    setAll({ agents: { ...a, ...patch } });
  };
  const number = (
    key: keyof typeof AGENT_RANGES,
    label: string,
    step: number,
    extra: { unit?: string; text?: string; lo?: number; hi?: number } = {},
  ) => {
    const lo = extra.lo ?? AGENT_RANGES[key][0];
    const hi = extra.hi ?? AGENT_RANGES[key][1];
    const above = lo === 0; // a capital, a volatility: above zero
    return (
      <NumberField
        label={label}
        text={extra.text ?? label}
        unit={extra.unit}
        value={a[key]}
        min={above ? undefined : lo}
        above={above ? lo : undefined}
        max={hi}
        step={step}
        onCommit={(v) => {
          set({ [key]: WHOLE.has(key) ? Math.round(v) : v });
        }}
      />
    );
  };

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>A new account</legend>
        <div className={styles.fields}>
          {number('account_capital', 'Account capital', 1000, { unit: '₪' })}
          {number('target_volatility_pct', 'Portfolio target volatility %', 1, {
            unit: '%',
            text: 'Portfolio target volatility',
          })}
        </div>
        <SettingChoice
          id="agents-limits-profile"
          label="Limits of"
          value={profile}
          all={PROFILE_IDS}
          names={PROFILE_NAMES}
          onChange={setProfile}
        />
        <LimitsFields
          value={a.limits[profile]}
          defaults={DEFAULT_LIMITS[profile]}
          onChange={(next) => {
            set({ limits: { ...a.limits, [profile]: next } });
          }}
        />
        <p className={styles.hint}>
          Start account, Start portfolio and New agent open with these; a portfolio takes the
          strictest of its profiles&apos; limits. An account already started keeps its own.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Recommendations</legend>
        <div className={styles.fields}>
          {number('recommendations', 'Recommendations a board', 1)}
          {number('board_capital', 'Board capital', 1000, { unit: '$' })}
          {number('board_target_volatility_pct', 'Board target volatility %', 1, {
            unit: '%',
            text: 'Board target volatility',
          })}
        </div>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={a.show_filter}
            onChange={(event) => {
              set({ show_filter: event.target.checked });
            }}
          />
          Show the meta-label filter
        </label>
        <p className={styles.hint}>
          Each ticket is sized on the board&apos;s capital over its count. A board made before keeps
          its numbers.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>The paper service</legend>
        <SettingChoice
          id="agents-poll"
          label="Checks every (seconds)"
          value={String(a.poll_s) as (typeof POLLS)[number]}
          all={POLLS}
          onChange={(v) => {
            set({ poll_s: Number(v) as Agents['poll_s'] });
          }}
        />
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={a.background_always}
            onChange={(event) => {
              set({ background_always: event.target.checked });
            }}
          />
          Background always, from the Windows sign-in
        </label>
        {!a.background_always && (
          <>
            <SettingChoice
              id="agents-from"
              label="Background from"
              value={String(a.background_from)}
              all={HOURS}
              names={HOUR_NAMES}
              onChange={(v) => {
                set({ background_from: Number(v) });
              }}
            />
            {number('background_hours', 'Background hours', 1)}
          </>
        )}
        <p className={styles.hint}>
          {a.background_always
            ? 'Around the clock, every day, so alerts reach Telegram while ChartLab is closed. '
            : 'Your computer\u2019s hours, on weekdays. '}
          The background task takes the change when it is installed again:{' '}
          <code>.\scripts\install-agents.ps1</code>
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Meta-label filter</legend>
        <div className={styles.fields}>
          {number('min_events', 'Events a model needs', 1)}
          {/* The hysteresis: down <= GAM <= up, each field held between the others. */}
          {number('epv_gam', 'Events a variable for GAM', 0.5, { lo: a.epv_down, hi: a.epv_up })}
          {number('epv_up', 'Up to GAM above', 0.5, { lo: a.epv_gam })}
          {number('epv_down', 'Down to linear below', 0.5, { hi: a.epv_gam })}
        </div>
        <p className={styles.hint}>
          Below the events a model needs, no filter. GAM needs at least its events a variable, kept
          until they fall below the lower one and taken back above the higher. Other minimums make
          another filter; today&apos;s is kept beside it.
        </p>
      </fieldset>
    </>
  );
}
