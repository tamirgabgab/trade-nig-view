import { useState } from 'react';

import { runHome, type HomeResult } from '../api/planner.ts';
import { toHomeRequest, usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerHomeBasics } from './PlannerHomeBasics.tsx';
import { PlannerHomeCosts } from './PlannerHomeCosts.tsx';
import { PlannerHomeResults } from './PlannerHomeResults.tsx';
import { PlannerHomeTaxes } from './PlannerHomeTaxes.tsx';
import { PlannerHomeTracks } from './PlannerHomeTracks.tsx';
import { PlannerInflation } from './PlannerInflation.tsx';
import { PlannerGuide } from './PlannerGuide.tsx';
import { PlannerSlot } from './PlannerSlot.tsx';
import { useHomeTaxes } from './useHomeTaxes.ts';
import { Button } from '../components/Button.tsx';
import { undoable } from './scenarioState.ts';
import { PlannerError } from './PlannerError.tsx';
import { problemOf, type PlannerProblem } from './plannerProblem.tsx';

/**
 * The planner's apartment side: a purchase with a mortgage, held and sold on one day. The inputs
 * are kept in the browser; the results come from POST /api/planner/home.
 */
export function PlannerHome({ hidden }: { hidden: boolean }) {
  const home = usePlannerHomeStore((s) => s.home);
  const reset = usePlannerHomeStore((s) => s.reset);
  const inflation = usePlannerStore((s) => s.form.inflation);
  const { taxes } = useHomeTaxes();
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<HomeResult | null>(null);
  const [error, setError] = useState<PlannerProblem | null>(null);

  const ready = taxes !== null && home.start !== '' && home.end !== '';
  const run = () => {
    if (!ready) return;
    setRunning(true);
    setError(null);
    runHome(toHomeRequest(home, inflation, taxes))
      .then(setResult)
      .catch((cause: unknown) => {
        setError(problemOf(cause));
        // Never an error above the results of an earlier, different plan.
        setResult(null);
      })
      .finally(() => {
        setRunning(false);
      });
  };

  return (
    <div
      className={styles.page}
      role="tabpanel"
      id="planner-panel-home"
      aria-labelledby="planner-tab-home"
      hidden={hidden}
    >
      <form
        id="planner-home"
        className={styles.form}
        // The number fields check their own range; the browser's step check would block Run.
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          run();
        }}
      >
        <h1 className={styles.title}>Planner: apartment</h1>
        <PlannerSlot />
        <PlannerHomeBasics />
        <PlannerHomeTracks />
        <PlannerHomeCosts />
        <PlannerHomeTaxes />
        <PlannerInflation />
        <div className={styles.actions}>
          <Button variant="primary" type="submit" disabled={running || !ready}>
            {running ? 'Running…' : 'Run'}
          </Button>
          <Button
            onClick={() => {
              undoable('Inputs reset', reset);
            }}
          >
            Reset inputs
          </Button>
        </div>
      </form>
      <div className={styles.results} aria-live="polite" aria-busy={running}>
        {error !== null && <PlannerError problem={error} />}
        {result === null && (
          <PlannerGuide
            answers="What an apartment bought with a mortgage costs while it is held, and what it nets when it is sold."
            steps={[
              'Set the apartment: its price, the equity, and the days it is bought and sold.',
              'Add the mortgage tracks, the owner costs and the taxes.',
              'Run: the net worth at the sale, its yearly return, each track and every month.',
            ]}
            note="The numbers are a model: compare a track with your bank’s offer before relying on it."
          >
            <Button type="submit" form="planner-home" disabled={running || !ready}>
              Run with these inputs
            </Button>
          </PlannerGuide>
        )}
        {result !== null && <PlannerHomeResults result={result} />}
      </div>
    </div>
  );
}
