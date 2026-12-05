import { useId, useState } from 'react';

import fieldStyles from '../components/Field.module.css';
import panel from '../components/IndicatorSettingsPanel.module.css';
import { Button } from '../components/Button.tsx';
import { type EquityKind, useEquityStore } from '../store/equityStore.ts';
import styles from './Planner.module.css';

/**
 * One of the employer's stocks: a symbol the app has, applied on Enter or when the field is left
 * (so the badge never marks a half-typed ticker), and Clear. `known` lists the symbols, or null
 * while they load or when they failed: nothing unchecked is applied then.
 */
export function PlannerEquityStock({
  kind,
  label,
  known,
}: {
  kind: EquityKind;
  label: string;
  known: readonly string[] | null;
}) {
  const symbol = useEquityStore((s) => s[kind]);
  const setStock = useEquityStore((s) => s.setStock);
  const [draft, setDraft] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const errorId = useId();
  const apply = () => {
    if (draft === null) return;
    const typed = draft.trim();
    // The app's own spelling of the symbol, whatever the case typed.
    const found = known?.find((k) => k.toUpperCase() === typed.toUpperCase());
    if (typed !== '' && found === undefined) {
      setProblem(
        known === null
          ? 'The app’s symbols have not loaded: try again in a moment.'
          : `${typed} is not a symbol the app has.`,
      );
      return;
    }
    setStock(kind, found ?? null);
    setDraft(null);
    setProblem(null);
  };
  return (
    <div className={styles.stock}>
      <label className={fieldStyles.field}>
        {label}
        <input
          className={panel.control}
          value={draft ?? symbol ?? ''}
          maxLength={24}
          spellCheck={false}
          placeholder="e.g. NVDA"
          list="planner-equity-symbols"
          aria-invalid={problem !== null}
          aria-describedby={problem === null ? undefined : errorId}
          onChange={(event) => {
            setDraft(event.target.value);
          }}
          onBlur={apply}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault();
              apply();
            }
          }}
        />
        {problem !== null && (
          <span id={errorId} className={fieldStyles.error} role="alert">
            {problem}
          </span>
        )}
      </label>
      {symbol !== null && (
        <Button
          onClick={() => {
            setStock(kind, null);
            setDraft(null);
            setProblem(null);
          }}
        >
          Clear {label}
        </Button>
      )}
    </div>
  );
}
