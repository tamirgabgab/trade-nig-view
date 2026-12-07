import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';
import type { WhyKnobs } from './whyView.ts';

/**
 * Settings › Day trading › What would change it (DT12, ADR 0132): how far and how finely the
 * Odds tab searches the last bar's close and range for the nearest flip of the decision.
 */
export function WhySettingsFields({
  why,
  edit,
}: {
  why: WhyKnobs;
  edit: (change: Partial<WhyKnobs>) => void;
}) {
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>What would change it</legend>
      <NumberField
        label="Close searched, sigmas times the square root of the horizon"
        text="Close searched, σ√h"
        value={why.close_sigmas}
        min={0.5}
        max={20}
        step={0.5}
        inline
        onCommit={(v) => {
          edit({ close_sigmas: v });
        }}
      />
      <NumberField
        label="Range searched, up to this multiple of the wicks"
        text="Wicks up to, times"
        value={why.range_max}
        min={1.5}
        max={20}
        step={0.5}
        inline
        onCommit={(v) => {
          edit({ range_max: v });
        }}
      />
      <NumberField
        label="Range's tolerance"
        text="Range's tolerance"
        value={why.range_tolerance}
        min={0.001}
        max={0.5}
        step={0.01}
        inline
        onCommit={(v) => {
          edit({ range_tolerance: v });
        }}
      />
      <NumberField
        label="Grid points each side before the bisection"
        text="Grid points each side"
        kind="count"
        value={why.steps}
        min={4}
        max={200}
        step={4}
        inline
        onCommit={(v) => {
          edit({ steps: Math.round(v) });
        }}
      />
      <p className={styles.hint}>
        The close is found to one tick; with no flip in the range the Odds tab says none and shows
        no number. A what-if of the model, not a recommendation.
      </p>
    </fieldset>
  );
}
