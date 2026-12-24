import { useEffect, useState } from 'react';

import { datesIn } from '../components/calendar.ts';
import type { PageTab } from '../routes.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import styles from './Planner.module.css';

/**
 * The top of a Planner result (UT7): one sentence that answers the tab's question from the run's
 * own values, this run's warnings open in amber, and the model's fixed assumptions folded into one
 * "Assumptions (N)", open on the tab's first run and folded after (Settings' `plannerSeen`).
 */
export function PlannerStory({
  tab,
  sentence,
  warnings,
  assumptions,
}: {
  tab: PageTab<'planner'>;
  sentence: string;
  warnings: string[];
  assumptions: string[];
}) {
  const seen = useSettingsStore((s) => s.general.plannerSeen.includes(tab));
  // The run that marks the tab seen keeps them open; a result after it folds them.
  const [open, setOpen] = useState(!seen);
  const [shown, setShown] = useState(assumptions);
  if (shown !== assumptions) {
    setShown(assumptions);
    setOpen(!seen);
  }
  useEffect(() => {
    if (seen || assumptions.length === 0) return;
    const { general, set } = useSettingsStore.getState();
    if (general.plannerSeen.includes(tab)) return; // StrictMode, or Withdraw's two results
    set({ general: { ...general, plannerSeen: [...general.plannerSeen, tab] } });
  }, [seen, tab, assumptions]);
  return (
    <>
      <p className={styles.story}>{sentence}</p>
      {warnings.map((warning) => (
        <p key={warning} className={styles.warning}>
          {datesIn(warning)}
        </p>
      ))}
      {assumptions.length > 0 && (
        <details
          className={styles.assumptions}
          open={open}
          onToggle={(event) => {
            setOpen(event.currentTarget.open);
          }}
        >
          <summary>Assumptions ({assumptions.length})</summary>
          {assumptions.map((assumption) => (
            <p key={assumption}>{datesIn(assumption)}</p>
          ))}
        </details>
      )}
    </>
  );
}
