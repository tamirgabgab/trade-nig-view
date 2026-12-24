import { useRef, useState } from 'react';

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
import { useRunBefore } from './useRunBefore.ts';
import { Button } from '../components/Button.tsx';
import { resetInputs } from './scenarioState.ts';
import { PlannerError } from './PlannerError.tsx';
import { PlannerRan } from './PlannerRan.tsx';
import { type Ran, ranWith, runOnCtrlEnter, useRequestSources } from './plannerRun.ts';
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
  useRequestSources();
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<HomeResult | null>(null);
  // What gave the result: an edit after it marks it (UI1).
  const [ran, setRan] = useState<Ran | null>(null);
  const inputs = useRef<HTMLFormElement>(null);
  const s = result?.summary;
  const before = useRunBefore(
    s === undefined || ran === null
      ? null
      : { key: ran.key, values: [s.net_worth, s.xirr, s.net_worth_real, s.xirr_real], rate: null },
  );
  const [error, setError] = useState<PlannerProblem | null>(null);

  const ready = taxes !== null && home.start !== '' && home.end !== '';
  const run = () => {
    if (!ready) return;
    setRunning(true);
    setError(null);
    const request = toHomeRequest(home, inflation, taxes);
    const of = ranWith(request);
    runHome(request)
      .then((next) => {
        setResult(next);
        setRan(of);
      })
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
        ref={inputs}
        className={styles.form}
        onKeyDown={runOnCtrlEnter}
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
              resetInputs(reset);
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
        <PlannerRan
          ran={result === null ? null : ran}
          now={() => (taxes === null ? null : toHomeRequest(home, inflation, taxes))}
          running={running}
          ready={ready}
          onAgain={() => inputs.current?.requestSubmit()}
        >
          {result !== null && <PlannerHomeResults result={result} before={before} />}
        </PlannerRan>
      </div>
    </div>
  );
}
