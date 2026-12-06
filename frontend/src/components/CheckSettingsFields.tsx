import { useState } from 'react';

import { HHMM } from './exitRulesView.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';
import type { CheckKnobs } from './sizingView.ts';

/**
 * Settings › Day trading › Pre-trade check (DT5, ADR 0126): the day's risk at the stops, its
 * trades and the entry window on the exchange's clock (an early close moves its end as much).
 */
export function CheckSettingsFields({
  check: c,
  edit,
}: {
  check: CheckKnobs;
  edit: (change: Partial<CheckKnobs>) => void;
}) {
  const [typed, setTyped] = useState<Partial<Record<'window_start' | 'window_end', string>>>({});
  const time = (key: 'window_start' | 'window_end', label: string) => {
    const text = typed[key] ?? c[key];
    const next = { ...c, [key]: text };
    const bad = !HHMM.test(text) || next.window_start >= next.window_end;
    return (
      <div className={`${panel.field} ${styles.wide}`}>
        <label htmlFor={`settings-${key}`} className={panel.label}>
          {label}
        </label>
        <input
          id={`settings-${key}`}
          className={panel.control}
          inputMode="numeric"
          value={text}
          aria-invalid={bad}
          onChange={(event) => {
            setTyped({ ...typed, [key]: event.target.value });
          }}
          onBlur={() => {
            if (!bad) edit({ [key]: text });
            setTyped({});
          }}
        />
      </div>
    );
  };
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Pre-trade check</legend>
      <NumberField
        label="Day's risk at the stops %"
        unit="%"
        value={c.day_loss_pct ?? 0}
        min={0}
        max={100}
        step={0.5}
        inline
        onCommit={(v) => {
          edit({ day_loss_pct: v === 0 ? null : v });
        }}
      />
      <NumberField
        label="Day's risk at the stops $"
        unit="$"
        kind="money"
        value={c.day_loss_usd ?? 0}
        min={0}
        max={1e12}
        step={50}
        inline
        onCommit={(v) => {
          edit({ day_loss_usd: v === 0 ? null : v });
        }}
      />
      <NumberField
        label="Trades a day"
        kind="count"
        value={c.trades_a_day ?? 0}
        min={0}
        max={1000}
        step={1}
        inline
        onCommit={(v) => {
          edit({ trades_a_day: Math.round(v) === 0 ? null : Math.round(v) });
        }}
      />
      {time('window_start', 'Entries from (exchange clock, HH:MM)')}
      {time('window_end', 'Entries until (exchange clock, HH:MM)')}
      <p className={styles.hint}>
        A ticket outside the window, past the day’s risk or trades, a second entry on the same
        symbol and side, a stale price, or a size over a limit is blocked, each with its fix. The
        other side of a position held is an exit: only warned. 0 turns a limit off. Coins trade
        around the clock: no window.
      </p>
    </fieldset>
  );
}
