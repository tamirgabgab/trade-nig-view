import { useRef, useState } from 'react';

import { runHindsight } from '../../api/hindsight.ts';
import { isStopped } from '../../api/jobs.ts';
import { Button } from '../../components/Button.tsx';
import {
  fromMarket,
  keepForm,
  missing,
  notCopied,
  toHindsight,
  useHindsightStore,
} from '../../store/hindsightStore.ts';
import { usePlannerStore } from '../../store/plannerStore.ts';
import styles from '../Planner.module.css';
import { PlannerError } from '../PlannerError.tsx';
import { PlannerGuide } from '../PlannerGuide.tsx';
import { ProblemContext, problemOf, type PlannerProblem } from '../plannerProblem.tsx';
import { PlannerProgress } from '../PlannerProgress.tsx';
import { PlannerRan } from '../PlannerRan.tsx';
import { ranWith, runOnCtrlEnter, useRequestSources, type Ran } from '../plannerRun.ts';
import { resetInputs, undoable } from '../scenarioState.ts';
import { useJob } from '../useJob.ts';
import own from './Hindsight.module.css';
import { HindsightCompare } from './HindsightCompare.tsx';
import type { HindsightRun } from './hindsightRun.ts';
import { HindsightFund } from './HindsightFund.tsx';
import { HindsightKnown } from './HindsightKnown.tsx';
import { HindsightMoney } from './HindsightMoney.tsx';
import { HindsightMore } from './HindsightMore.tsx';
import { HindsightPeriods } from './HindsightPeriods.tsx';
import { HindsightResults } from './HindsightResults.tsx';
import { HindsightRhythm } from './HindsightRhythm.tsx';
import { clash } from './hindsightClashes.ts';
import { HindsightStocks } from './HindsightStocks.tsx';

/**
 * The Hindsight tab (MX3a, ADR 0281): the most a list of stocks could have left on these deposits
 * under the limits typed, net of every cost and tax, and what was done on the way. The form is
 * kept in the browser; the results come from POST /api/planner/hindsight/job.
 */
export function PlannerHindsight({ hidden }: { hidden: boolean }) {
  const form = useHindsightStore((s) => s.form);
  const [running, setRunning] = useState(false);
  const [shown, setShown] = useState<(HindsightRun & { ran: Ran }) | null>(null);
  // The error, with the inputs it was for: an edit clears it.
  const [failed, setFailed] = useState<{ problem: PlannerProblem; form: typeof form } | null>(null);
  const error = failed?.form === form ? failed.problem : null;
  const inputs = useRef<HTMLFormElement>(null);
  const job = useJob('planner:hindsight', 'Hindsight', 'hindsight');
  useRequestSources();
  const lacks = missing(form) ?? clash(form);
  const ready = lacks === null;

  const run = () => {
    const request = toHindsight(form);
    setRunning(true);
    setFailed(null);
    runHindsight(request, job.watch())
      .then((result) => {
        const stocks = result.line.holdings.filter((h) => h.kind === 'stock');
        useHindsightStore.getState().paint(stocks.map((h) => h.name));
        setShown({ result, ran: ranWith(request), request, form });
        job.finish(true);
      })
      .catch((cause: unknown) => {
        job.finish(false);
        if (isStopped(cause)) return;
        setFailed({ problem: problemOf(cause), form });
        // Never an error above the results of an earlier, different request.
        setShown(null);
      })
      .finally(() => {
        setRunning(false);
      });
  };
  // A fix moves the date and waits for Run: the user sees what changed first.
  const apply = (field: string, day: string) => {
    if (field === 'hindsight_end') useHindsightStore.getState().update({ end: day });
  };
  const copy = () => {
    const market = usePlannerStore.getState().form;
    const left = notCopied(market);
    undoable(
      'Copied from the Market plan: its stocks, deposits, dates, costs and tax.' +
        (left.length === 0 ? '' : ` Not copied: ${left.join(' and ')}.`),
      () => {
        useHindsightStore.getState().update(fromMarket(market, form));
      },
      keepForm,
    );
  };

  return (
    <div
      className={styles.page}
      role="tabpanel"
      id="planner-panel-hindsight"
      aria-labelledby="planner-tab-hindsight"
      hidden={hidden}
    >
      <ProblemContext value={{ problem: error, apply }}>
        <form
          id="planner-hindsight"
          ref={inputs}
          className={styles.form}
          onKeyDown={runOnCtrlEnter}
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            if (ready && !running) run();
          }}
        >
          <h1 className={styles.title}>Planner: the best route in hindsight</h1>
          <div className={own.buttons}>
            <Button size="sm" onClick={copy}>
              Use the Market plan’s inputs
            </Button>
          </div>
          <HindsightMoney />
          <HindsightStocks />
          <HindsightRhythm />
          <HindsightMore />
          <div className={styles.actions}>
            <Button variant="primary" type="submit" disabled={running || !ready}>
              {running ? 'Running…' : 'Run'}
            </Button>
            <Button
              onClick={() => {
                resetInputs(useHindsightStore.getState().reset, keepForm);
              }}
            >
              Reset inputs
            </Button>
            {!ready && <span className={styles.note}>{lacks}</span>}
          </div>
        </form>
      </ProblemContext>
      <div className={styles.results} aria-live="polite" aria-busy={running}>
        {running && (
          <PlannerProgress label="Hindsight" progress={job.progress} onCancel={job.cancel} />
        )}
        {error !== null && (
          <PlannerError problem={error} shown={['hindsight_start', 'hindsight_end']} />
        )}
        {shown === null && (
          <PlannerGuide
            answers="The most these stocks could have left on your deposits had every decision been the best one, after costs and tax, and what was bought and sold on the way."
            steps={[
              'Enter the money: one deposit at the start, repeated ones or exact dates.',
              'Add the stocks to choose from, and pick how often one may buy and switch.',
              'Run: the final sum, its yearly return, and every purchase and sale by date.',
            ]}
            note="It knows the future, so it is a ceiling for the past and says nothing about the next years."
          >
            <Button type="submit" form="planner-hindsight" disabled={running || !ready}>
              Run with these inputs
            </Button>
          </PlannerGuide>
        )}
        <PlannerRan
          ran={shown?.ran ?? null}
          now={() => toHindsight(form)}
          running={running}
          ready={ready}
          onAgain={() => inputs.current?.requestSubmit()}
        >
          {shown !== null && (
            <HindsightResults result={shown.result} limits={shown.request.limits} />
          )}
          <HindsightCompare run={shown} />
          <HindsightPeriods run={shown} />
          <HindsightFund run={shown} />
          <HindsightKnown run={shown} />
        </PlannerRan>
      </div>
    </div>
  );
}
