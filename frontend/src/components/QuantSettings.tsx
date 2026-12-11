import { QUANT_RANGES, type QuantSettings as Quant } from '../store/quantSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { LearnLink } from './LearnLink.tsx';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';

const FIELDS: { key: keyof Quant; label: string; unit?: string; step: number }[] = [
  { key: 'window', label: 'Regression window', unit: 'days', step: 1 },
  { key: 'min_half_life', label: 'Shortest half-life', unit: 'days', step: 1 },
  { key: 'max_half_life', label: 'Longest half-life', unit: 'days', step: 1 },
  { key: 'entry', label: 'Candidate beyond |s|', step: 0.05 },
  { key: 'exit', label: 'Exit inside |s|', step: 0.05 },
];

/**
 * Settings › Quant (QB1, ADR 0142): the residual's regression window and half-life band (the
 * Sectors view's Residuals tab and the Odds tab's s-score source), and the s-score levels the
 * tab marks. A change that would reverse the band or put the exit at the entry is not kept.
 */
export function QuantSettings() {
  const q = useSettingsStore((s) => s.quant);
  const set = useSettingsStore((s) => s.set);

  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Residual s-score</legend>
      <div className={styles.fields}>
        {FIELDS.map((f) => (
          <NumberField
            key={f.key}
            label={f.label}
            unit={f.unit}
            value={q[f.key]}
            {...(f.key === 'entry'
              ? { above: QUANT_RANGES.entry[0] }
              : { min: QUANT_RANGES[f.key][0] })}
            max={QUANT_RANGES[f.key][1]}
            step={f.step}
            onCommit={(v) => {
              const next = { ...q, [f.key]: v };
              if (next.min_half_life <= next.max_half_life && next.exit < next.entry) {
                set({ quant: next });
              }
            }}
          />
        ))}
      </div>
      <p className={styles.hint}>
        Each stock&apos;s daily returns are regressed on SPY and its sector ETF over the window; the
        s-score is shown only when the residual&apos;s half-life is inside the band.{' '}
        <LearnLink target="residual-mean-reversion">How it works</LearnLink>
      </p>
    </fieldset>
  );
}
