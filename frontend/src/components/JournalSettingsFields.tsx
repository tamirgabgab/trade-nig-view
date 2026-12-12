import panel from './IndicatorSettingsPanel.module.css';
import type { JournalKnobs } from './journalView.ts';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';

/**
 * Settings › Day trading › Journal (DT13, ADR 0133): how the Trade plan's Journal tab bins the
 * user's confidence, and how many closed decisions a bin, a Brier score and a lesson's tag (LP4)
 * need before they show.
 */
export function JournalSettingsFields({
  journal,
  edit,
}: {
  journal: JournalKnobs;
  edit: (change: Partial<JournalKnobs>) => void;
}) {
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Journal</legend>
      <NumberField
        label="Reliability bins"
        kind="count"
        value={journal.bins}
        min={2}
        max={20}
        step={1}
        inline
        onCommit={(v) => {
          edit({ bins: Math.round(v) });
        }}
      />
      <NumberField
        label="Decisions a bin needs"
        kind="count"
        value={journal.min_bin}
        min={1}
        max={1000}
        step={1}
        inline
        onCommit={(v) => {
          edit({ min_bin: Math.round(v) });
        }}
      />
      <NumberField
        label="Decisions a Brier score needs"
        kind="count"
        value={journal.min_brier}
        min={1}
        max={10000}
        step={5}
        inline
        onCommit={(v) => {
          edit({ min_brier: Math.round(v) });
        }}
      />
      <NumberField
        label="Decisions a tag needs"
        kind="count"
        value={journal.min_tag}
        min={1}
        max={1000}
        step={1}
        inline
        onCommit={(v) => {
          edit({ min_tag: Math.round(v) });
        }}
      />
      <p className={styles.hint}>
        Under its minimum a bin or a score says Not enough yet and shows no number; a tag, a
        strategy or an hour of the Lessons says too few and is left out of the family test. A
        recorded decision keeps its own numbers: these change only how the journal is scored.
      </p>
    </fieldset>
  );
}
