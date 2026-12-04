import { useId } from 'react';

import type { Limits } from '../api/accounts.ts';
import { NumberField } from '../components/NumberField.tsx';
import styles from './Agents.module.css';

type Key = keyof Limits;

/** Each limit: its name, unit, what it does, its range, and its value when turned on with no
 *  default (the profile has it off). */
const ROWS: readonly [Key, string, string, string, number, number][] = [
  ['max_exposure_pct', 'Exposure', '%', 'The most of the equity in the market at once', 100, 100],
  ['max_symbol_pct', 'Per symbol', '%', 'The most of the equity in one symbol', 100, 25],
  ['max_positions', 'Positions', '', 'The most symbols held at once', 50, 10],
  [
    'daily_loss_pct',
    'Daily loss',
    '%',
    'Down this much since the last session’s close: no new entry until the next session',
    100,
    3,
  ],
  [
    'kill_drawdown_pct',
    'Kill switch',
    '%',
    'Down this much from its peak: everything is sold and it stops for good',
    100,
    20,
  ],
];

/**
 * An account's limits (AG4, ADR 0094): each on (a number) or off. Turned on, a limit starts at
 * its default (`defaults`: the profile's, or the strictest of a portfolio's profiles).
 */
export function LimitsFields({
  value,
  defaults,
  onChange,
}: {
  value: Limits;
  defaults: Limits | undefined;
  onChange: (next: Limits) => void;
}) {
  const id = useId();
  return (
    <fieldset className={styles.formField}>
      <legend>Limits</legend>
      {ROWS.map(([key, name, unit, hint, max, fallback]) => {
        const v = value[key];
        return (
          <div key={key} className={styles.limit} title={hint}>
            <input
              id={`${id}-${key}`}
              type="checkbox"
              aria-label={`${name} limit`}
              checked={v != null}
              onChange={(e) => {
                onChange({
                  ...value,
                  [key]: e.target.checked ? (defaults?.[key] ?? fallback) : null,
                });
              }}
            />
            {v != null ? (
              <NumberField
                label={unit === '' ? name : `${name} ${unit}`}
                text={name}
                unit={unit === '' ? undefined : unit}
                value={v}
                above={0}
                max={max}
                step={1}
                onCommit={(n) => {
                  onChange({
                    ...value,
                    [key]: key === 'max_positions' ? Math.max(1, Math.round(n)) : n,
                  });
                }}
              />
            ) : (
              <label htmlFor={`${id}-${key}`} className={styles.muted}>
                {name}: off
              </label>
            )}
          </div>
        );
      })}
    </fieldset>
  );
}
