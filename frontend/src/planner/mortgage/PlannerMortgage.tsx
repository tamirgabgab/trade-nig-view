import { useRef, useState } from 'react';

import { runMortgage, type MortgageResult } from '../../api/mortgage.ts';
import { Button } from '../../components/Button.tsx';
import {
  keepMortgage,
  lacks,
  toMortgage,
  useMortgageStore,
  type MortgageForm,
} from '../../store/mortgageStore.ts';
import styles from '../Planner.module.css';
import { PlannerError } from '../PlannerError.tsx';
import { PlannerGuide } from '../PlannerGuide.tsx';
import { ProblemContext, problemOf, type PlannerProblem } from '../plannerProblem.tsx';
import { PlannerRan } from '../PlannerRan.tsx';
import { ranWith, runOnCtrlEnter, useRequestSources, type Ran } from '../plannerRun.ts';
import { resetInputs } from '../scenarioState.ts';
import { MortgageAssumed } from './MortgageAssumed.tsx';
import { MortgageLoan } from './MortgageLoan.tsx';
import { MortgageMoney } from './MortgageMoney.tsx';
import { MortgageRepaid } from './MortgageRepaid.tsx';
import { MortgageResults } from './MortgageResults.tsx';

/** The fields whose refusal shows under them. */
const UNDER = ['mortgage_start', 'mortgage_day', 'mortgage_amount'];

/**
 * The Mortgage tab (MG2, ADR 0301): repay a part of a loan and shorten it, repay it and pay less a
 * month, or invest the money; and the return from which investing wins. The form is kept in the
 * browser; the results come from POST /api/planner/mortgage, or from the ledger's when the money is
 * a holding's. Nothing is sold or written.
 */
export function PlannerMortgage({ hidden }: { hidden: boolean }) {
  const form = useMortgageStore((s) => s.form);
  const [running, setRunning] = useState<'run' | 'draw' | null>(null);
  const [shown, setShown] = useState<{
    result: MortgageResult;
    form: MortgageForm;
    ran: Ran;
  } | null>(null);
  // The error, with the inputs it was for: an edit clears it. A draw's is of the run on screen, so it
  // stays, under no field.
  const [failed, setFailed] = useState<{
    problem: PlannerProblem;
    form: MortgageForm;
    draw: boolean;
  } | null>(null);
  const error =
    failed?.form === form
      ? failed.problem
      : failed?.draw === true
        ? { message: failed.problem.message }
        : null;
  const inputs = useRef<HTMLFormElement>(null);
  useRequestSources();
  const missing = lacks(form);
  const ready = missing === null;

  /** Drawing worlds asks for the same answer, with the range of its bars. */
  const run = (of: MortgageForm, draw = false) => {
    const request = toMortgage(of);
    setRunning(draw ? 'draw' : 'run');
    setFailed(null);
    runMortgage({ ...request, draw })
      .then((result) => {
        setShown({ result, form: of, ran: ranWith(request) });
      })
      .catch((cause: unknown) => {
        const problem = problemOf(cause);
        if (draw) problem.message = `Worlds not drawn: ${problem.message}`;
        setFailed({ problem, form: of, draw });
        // Never an error above the results of an earlier, different request; a draw is of the same.
        if (!draw) setShown(null);
      })
      .finally(() => {
        setRunning(null);
      });
  };

  return (
    <div
      className={styles.page}
      role="tabpanel"
      id="planner-panel-mortgage"
      aria-labelledby="planner-tab-mortgage"
      hidden={hidden}
    >
      {/* No refusal here has a fix to apply. */}
      <ProblemContext value={{ problem: error, apply: () => undefined }}>
        <form
          id="planner-mortgage"
          ref={inputs}
          className={styles.form}
          onKeyDown={runOnCtrlEnter}
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            if (ready && running === null) run(form);
          }}
        >
          <h1 className={styles.title}>Planner: repay the mortgage, or invest</h1>
          <MortgageLoan />
          <MortgageRepaid />
          <MortgageMoney />
          <MortgageAssumed />
          <div className={styles.actions}>
            <Button variant="primary" type="submit" disabled={running !== null || !ready}>
              {running === 'run' ? 'Running…' : 'Run'}
            </Button>
            <Button
              onClick={() => {
                resetInputs(useMortgageStore.getState().reset, keepMortgage);
              }}
            >
              Reset inputs
            </Button>
            {missing !== null && <span className={styles.note}>{missing}</span>}
          </div>
        </form>
      </ProblemContext>
      <div className={styles.results} aria-live="polite" aria-busy={running !== null}>
        {error !== null && <PlannerError problem={error} shown={UNDER} />}
        {shown === null && (
          <PlannerGuide
            answers="What repaying a part of a mortgage early costs and saves, beside investing the same money, and from which yearly return investing wins."
            steps={[
              'Enter the loan by its tracks: what is left of each, its rate and its length. An example is there.',
              'Pick the track, the amount and the day, and where the money comes from.',
              'Run: the three ways side by side, the bank’s fee, and the return that decides.',
            ]}
            note="An estimate, not financial advice: the bank’s own statement decides the fee."
          >
            <Button type="submit" form="planner-mortgage" disabled={running !== null || !ready}>
              Run with these inputs
            </Button>
          </PlannerGuide>
        )}
        <PlannerRan
          ran={shown?.ran ?? null}
          now={() => toMortgage(form)}
          running={running !== null}
          ready={ready}
          onAgain={() => inputs.current?.requestSubmit()}
        >
          {shown !== null && (
            <MortgageResults
              result={shown.result}
              form={shown.form}
              drawing={running === 'draw'}
              onDraw={() => {
                run(shown.form, true);
              }}
            />
          )}
        </PlannerRan>
      </div>
    </div>
  );
}
