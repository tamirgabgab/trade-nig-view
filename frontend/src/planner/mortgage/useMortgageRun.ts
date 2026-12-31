import { useState } from 'react';

import type { MortgageForm } from '../../store/mortgageStore.ts';
import { problemOf, type PlannerProblem } from '../plannerProblem.tsx';
import { ranWith, type Ran } from '../plannerRun.ts';

/** The runs of one mode of the Mortgage tab: the last answer with the form it was for. `draw` asks
 *  for the same answer again, with its drawn worlds. */
export function useMortgageRun<Q, R>(
  form: MortgageForm,
  toRequest: (form: MortgageForm) => Q,
  ask: (request: Q, draw: boolean) => Promise<R>,
) {
  const [running, setRunning] = useState<'run' | 'draw' | null>(null);
  const [answer, setAnswer] = useState<{
    shown: { result: R; form: MortgageForm };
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

  const start = (of: MortgageForm, draw: boolean) => {
    const request = toRequest(of);
    setRunning(draw ? 'draw' : 'run');
    setFailed(null);
    ask(request, draw)
      .then((result) => {
        setAnswer({ shown: { result, form: of }, ran: ranWith(request) });
      })
      .catch((cause: unknown) => {
        const problem = problemOf(cause);
        if (draw) problem.message = `Worlds not drawn: ${problem.message}`;
        setFailed({ problem, form: of, draw });
        // Never an error above the results of an earlier, different request; a draw is of the same.
        if (!draw) setAnswer(null);
      })
      .finally(() => {
        setRunning(null);
      });
  };
  return {
    shown: answer?.shown ?? null,
    ran: answer?.ran ?? null,
    running,
    error,
    now: () => toRequest(form),
    run: () => {
      start(form, false);
    },
    draw: () => {
      if (answer !== null) start(answer.shown.form, true);
    },
  };
}
