import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';
import type { SizingKnobs } from './sizingView.ts';

type Key = keyof SizingKnobs;

/** A field of the group: a share is shown in % (× 100); a limit that may be off shows 0 for off. */
interface Spec {
  key: Key;
  label: string;
  unit?: string;
  min?: number;
  max: number;
  step: number;
  share?: boolean;
  off?: boolean;
  whole?: boolean;
}

/**
 * Settings › Day trading › Sizing (DT4, ADR 0126): the account sized on when no paper account is
 * chosen, the limits a size takes the smallest of (a % and a $ of one limit: the stricter), Kelly's
 * share and the evidence ladder. The ladder's fields keep moderate no stricter than strong.
 */
export function SizingSettingsFields({
  sizing: s,
  edit,
}: {
  sizing: SizingKnobs;
  edit: (change: Partial<SizingKnobs>) => void;
}) {
  const pct = (x: number | null | undefined) => (x ?? 0) * 100;
  const specs: Spec[] = [
    { key: 'account', label: 'Account', unit: '$', min: 1, max: 1e12, step: 1000 },
    { key: 'cash', label: 'Cash (0: all of it)', unit: '$', max: 1e12, step: 1000, off: true },
    {
      key: 'max_loss_pct',
      label: 'Max loss a trade %',
      unit: '%',
      max: 100,
      step: 0.25,
      off: true,
    },
    { key: 'max_loss_usd', label: 'Max loss a trade $', unit: '$', max: 1e12, step: 50, off: true },
    { key: 'position_cap_pct', label: 'Position cap %', unit: '%', max: 100, step: 5, off: true },
    {
      key: 'position_cap_usd',
      label: 'Position cap $',
      unit: '$',
      max: 1e12,
      step: 500,
      off: true,
    },
    {
      key: 'largest_order_usd',
      label: 'Largest order $',
      unit: '$',
      max: 1e12,
      step: 1000,
      off: true,
    },
    { key: 'cash_buffer_pct', label: 'Cash buffer %', unit: '%', max: 99, step: 1 },
    { key: 'min_reward_risk', label: 'Least reward to risk', max: 20, step: 0.25 },
    {
      key: 'quote_max_age_min',
      label: 'Oldest price to size on',
      unit: 'min',
      min: 1,
      max: 1440,
      step: 1,
    },
    { key: 'kelly_fraction', label: 'Kelly share %', unit: '%', max: 100, step: 5, share: true },
    {
      key: 'moderate_n',
      label: 'Moderate: firings',
      min: 1,
      max: s.strong_n,
      step: 5,
      whole: true,
    },
    {
      key: 'strong_n',
      label: 'Strong: firings',
      min: s.moderate_n,
      max: 1e5,
      step: 10,
      whole: true,
    },
    {
      key: 'moderate_width',
      label: 'Moderate: widest interval %',
      unit: '%',
      min: pct(s.strong_width),
      max: 100,
      step: 1,
      share: true,
    },
    {
      key: 'strong_width',
      label: 'Strong: widest interval %',
      unit: '%',
      min: 1,
      max: pct(s.moderate_width),
      step: 1,
      share: true,
    },
    {
      key: 'moderate_pbo',
      label: 'Moderate: highest PBO %',
      unit: '%',
      min: pct(s.strong_pbo),
      max: 100,
      step: 5,
      share: true,
    },
    {
      key: 'strong_pbo',
      label: 'Strong: highest PBO %',
      unit: '%',
      max: pct(s.moderate_pbo),
      step: 5,
      share: true,
    },
    { key: 'recent_min', label: 'Recent firings to agree', min: 1, max: 1e4, step: 1, whole: true },
    {
      key: 'cap_thin',
      label: 'Thin: share of the max loss %',
      unit: '%',
      max: pct(s.cap_moderate),
      step: 5,
      share: true,
    },
    {
      key: 'cap_moderate',
      label: 'Moderate: share of the max loss %',
      unit: '%',
      min: pct(s.cap_thin),
      max: pct(s.cap_strong),
      step: 5,
      share: true,
    },
    {
      key: 'cap_strong',
      label: 'Strong: share of the max loss %',
      unit: '%',
      min: pct(s.cap_moderate),
      max: 100,
      step: 5,
      share: true,
    },
    {
      key: 'correlation_days',
      label: 'Correlation, daily returns',
      unit: 'days',
      min: 20,
      max: 750,
      step: 10,
      whole: true,
    },
    {
      key: 'min_slice_pct',
      label: 'Smallest slice of a list %',
      unit: '%',
      max: 100,
      step: 1,
      off: true,
    },
    {
      key: 'min_slice_usd',
      label: 'Smallest slice of a list $',
      unit: '$',
      max: 1e12,
      step: 100,
      off: true,
    },
  ];
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Sizing</legend>
      {specs.map((f) => {
        const stored = s[f.key] ?? 0;
        return (
          <NumberField
            key={f.key}
            label={f.label}
            unit={f.unit}
            kind={f.whole === true ? 'count' : f.unit === '$' ? 'money' : undefined}
            value={f.share === true ? stored * 100 : stored}
            min={f.min ?? 0}
            max={f.max}
            step={f.step}
            inline
            onCommit={(v) => {
              const value = f.whole === true ? Math.round(v) : f.share === true ? v / 100 : v;
              edit({ [f.key]: f.off === true && value === 0 ? null : value });
            }}
          />
        );
      })}
      <p className={styles.hint}>
        A size is the smallest any limit allows; a limit in % and in $ takes the stricter, 0 turns
        it off. Kelly is read at the low end of the History Run’s interval. The ladder caps the risk
        by how much evidence there is: thin evidence risks the smallest share.
      </p>
    </fieldset>
  );
}
