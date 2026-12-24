import { useRef, type ReactNode } from 'react';

import { StaleLine } from '../components/StaleLine.tsx';
import old from '../components/StaleLine.module.css';
import { useEquityStore } from '../store/equityStore.ts';
import { useIssuerStore } from '../store/issuerStore.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import styles from './Planner.module.css';
import { ranWith, type Ran } from './plannerRun.ts';

/**
 * A run's results, and whether they are still those of the inputs on screen (UI1, ADR 0254). The
 * test is on the requests: what the inputs would send now against what the run sent, so a value put
 * back clears the mark and an input the run does not use never sets it. Results of other inputs
 * stay readable, dimmed under a line that says so.
 */
export function PlannerRan({
  ran,
  now,
  running,
  onAgain,
  children,
}: {
  /** Null: no results. */
  ran: Ran | null;
  /** The requests the inputs would send now; null while they cannot be built. */
  now: () => unknown;
  running: boolean;
  onAgain: () => void;
  children: ReactNode;
}) {
  // What a request reads beside the tab's own form: a change in one is a change of the inputs.
  useSettingsStore((s) => s.planner);
  useSettingsStore((s) => s.equity);
  useIssuerStore((s) => s.issuers);
  useEquityStore();
  const slot = usePlannerStore((s) => s.slot);
  const results = useRef<HTMLDivElement>(null);
  const requests = ran === null ? null : now();
  const stale = ran !== null && requests !== null && ranWith(requests).key !== ran.key;
  // Another option's run, while its own form is not the one on screen.
  const other = ran?.slot != null && ran.slot !== slot ? ran.slot : null;
  return (
    <>
      {stale && (
        <StaleLine
          className={styles.stale}
          text={
            other === null
              ? 'The inputs changed since this run.'
              : `These are option ${other.toUpperCase()}’s results.`
          }
          action={other === null ? 'Run again' : `Run option ${slot.toUpperCase()}`}
          running={running}
          results={results}
          onAgain={onAgain}
        />
      )}
      <div ref={results} className={old.results} data-stale={stale ? '' : undefined} tabIndex={-1}>
        {children}
      </div>
    </>
  );
}
