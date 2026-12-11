import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { CALIBRATIONS, type OddsKnobs } from './oddsView.ts';
import styles from './SettingsDialog.module.css';

/**
 * Settings › Day trading › Probabilities (DT11, ADR 0130): the conformal ranges' two coverages,
 * the calibration method and its Platt threshold, and the minimums under which the Odds tab shows
 * "not enough yet" and no number.
 */
export function ProbabilitySettingsFields({
  odds,
  edit,
}: {
  odds: OddsKnobs;
  edit: (change: Partial<OddsKnobs>) => void;
}) {
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Probabilities</legend>
      <NumberField
        label="Range coverage, lower %"
        text="Coverage, lower"
        unit="%"
        value={odds.coverage_low * 100}
        min={50}
        max={Math.min(99, odds.coverage_high * 100 - 0.5)}
        step={1}
        inline
        onCommit={(v) => {
          edit({ coverage_low: v / 100 });
        }}
      />
      <NumberField
        label="Range coverage, higher %"
        text="Coverage, higher"
        unit="%"
        value={odds.coverage_high * 100}
        min={Math.max(50, odds.coverage_low * 100 + 0.5)}
        max={99.5}
        step={1}
        inline
        onCommit={(v) => {
          edit({ coverage_high: v / 100 });
        }}
      />
      <div className={panel.field}>
        <label htmlFor="settings-calibration" className={panel.label}>
          Calibration
        </label>
        <select
          id="settings-calibration"
          className={panel.control}
          value={odds.calibration}
          onChange={(event) => {
            const method = CALIBRATIONS.find(([k]) => k === event.target.value)?.[0];
            if (method !== undefined) edit({ calibration: method });
          }}
        >
          {CALIBRATIONS.map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <NumberField
        label="Platt below, calibration points"
        kind="count"
        value={odds.platt_below}
        min={10}
        max={100_000}
        step={50}
        inline
        onCommit={(v) => {
          edit({ platt_below: Math.round(v) });
        }}
      />
      <NumberField
        label="Least events (target or stop) for a probability"
        text="Least events"
        kind="count"
        value={odds.min_events}
        min={5}
        max={10_000}
        step={5}
        inline
        onCommit={(v) => {
          edit({ min_events: Math.round(v) });
        }}
      />
      <NumberField
        label="Least residuals for a range"
        text="Least residuals"
        kind="count"
        value={odds.min_residuals}
        min={10}
        max={100_000}
        step={10}
        inline
        onCommit={(v) => {
          edit({ min_residuals: Math.round(v) });
        }}
      />
      <NumberField
        label="Least points in an isotonic end block"
        text="Least points at an end"
        kind="count"
        value={odds.min_end_block}
        min={1}
        max={10_000}
        step={5}
        inline
        onCommit={(v) => {
          edit({ min_end_block: Math.round(v) });
        }}
      />
      <NumberField
        label="Beats the constant with confidence %"
        text="Beats with confidence"
        unit="%"
        value={odds.beats_confidence * 100}
        min={50}
        max={99.9}
        step={1}
        inline
        onCommit={(v) => {
          edit({ beats_confidence: Math.round(v * 10) / 1000 }); // 99.9 / 100 is 0.9990000000000001
        }}
      />
      <p className={styles.hint}>
        Under the least events or residuals the Odds tab says how many are missing and shows no
        number; a probability is information, not a recommendation. An isotonic map’s lowest or
        highest block with fewer points pools with its neighbour, so a few top scores that all hit
        do not read as a certain 100%. “Beats the constant” needs the skill’s lower bound above 0 at
        this confidence (a Diebold-Mariano test); else the Odds tab says it cannot tell yet.
      </p>
    </fieldset>
  );
}
