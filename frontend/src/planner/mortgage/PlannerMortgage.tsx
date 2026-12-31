import { useRef } from 'react';

import { refinanceMortgage, runMortgage } from '../../api/mortgage.ts';
import { Button } from '../../components/Button.tsx';
import { SegmentedControl } from '../../components/SegmentedControl.tsx';
import {
  keepMortgage,
  lacks,
  toMortgage,
  toRefinance,
  useMortgageStore,
} from '../../store/mortgageStore.ts';
import styles from '../Planner.module.css';
import { PlannerError } from '../PlannerError.tsx';
import { PlannerGuide } from '../PlannerGuide.tsx';
import { PlannerLearn } from '../PlannerLearn.tsx';
import { ProblemContext } from '../plannerProblem.tsx';
import { PlannerRan } from '../PlannerRan.tsx';
import { runOnCtrlEnter, useRequestSources } from '../plannerRun.ts';
import { resetInputs } from '../scenarioState.ts';
import { MortgageAssumed } from './MortgageAssumed.tsx';
import { MortgageLoan } from './MortgageLoan.tsx';
import { MortgageMoney } from './MortgageMoney.tsx';
import { MortgageOffers } from './MortgageOffers.tsx';
import { MortgageRefinanced } from './MortgageRefinanced.tsx';
import { MortgageRepaid } from './MortgageRepaid.tsx';
import { MortgageResults } from './MortgageResults.tsx';
import { useMortgageRun } from './useMortgageRun.ts';

/** The fields whose refusal shows under them. */
const UNDER = ['mortgage_start', 'mortgage_day', 'mortgage_amount'];

const MODES = [
  { value: 'repay', label: 'Repay or invest' },
  { value: 'refinance', label: 'Refinance' },
] as const;
const LOAN =
  'Enter the loan by its tracks: what is left of each, its rate and its length. An example is there.';
const REPAY = {
  answers:
    'What repaying a part of a mortgage early costs and saves, beside investing the same money, and from which yearly return investing wins.',
  steps: [
    LOAN,
    'Pick the track, the amount and the day, and where the money comes from.',
    'Run: the three ways side by side, the bank’s fee, and the return that decides.',
  ],
};
const REFINANCE = {
  answers:
    'What replacing tracks of a mortgage by new ones gains after the bank’s fee, below which rate it pays, and whether to wait.',
  steps: [
    LOAN,
    'Mark the tracks to replace, and type the rate and the length you were offered. A rate starts at today’s average.',
    'Run: the gain by track, the rate that decides, what waiting is worth, and the same in every month since 2013.',
  ],
};

/**
 * The Mortgage tab (MG2, ADR 0301): repay a part of a loan and shorten it, repay it and pay less a
 * month, or invest the money; and the return from which investing wins. Or refinance it (MG4, ADR
 * 0303). The form is kept in the browser; the results come from POST /api/planner/mortgage, or from
 * the ledger's when the money is a holding's. Nothing is sold or written.
 */
export function PlannerMortgage({ hidden }: { hidden: boolean }) {
  const form = useMortgageStore((s) => s.form);
  const mode = useMortgageStore((s) => s.mode);
  const setMode = useMortgageStore((s) => s.setMode);
  // Drawing worlds asks for the same answer, with the range of its bars.
  const repay = useMortgageRun(form, toMortgage, (request, draw) =>
    runMortgage({ ...request, draw }),
  );
  const refinance = useMortgageRun(form, toRefinance, refinanceMortgage);
  const refinancing = mode === 'refinance';
  const { run, running, ran, error } = refinancing ? refinance : repay;
  const inputs = useRef<HTMLFormElement>(null);
  useRequestSources();
  const missing = lacks(form, mode);
  const ready = missing === null;
  const again = () => inputs.current?.requestSubmit();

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
            if (ready && running === null) run();
          }}
        >
          <h1 className={styles.title}>
            {refinancing
              ? 'Planner: refinance the mortgage'
              : 'Planner: repay the mortgage, or invest'}
          </h1>
          <SegmentedControl
            label="What to do with the loan"
            options={MODES}
            value={mode}
            onChange={setMode}
            className={styles.modes}
          />
          {refinancing ? (
            <PlannerLearn page="refinancing">Refinancing a mortgage</PlannerLearn>
          ) : (
            <PlannerLearn page="repay-or-invest">Repay a mortgage early, or invest</PlannerLearn>
          )}
          <MortgageLoan />
          {refinancing ? (
            <MortgageOffers />
          ) : (
            <>
              <MortgageRepaid />
              <MortgageMoney />
            </>
          )}
          <MortgageAssumed invests={!refinancing} />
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
        {ran === null && (
          <PlannerGuide
            {...(refinancing ? REFINANCE : REPAY)}
            note="An estimate, not financial advice: the bank’s own statement decides the fee."
          >
            <Button type="submit" form="planner-mortgage" disabled={running !== null || !ready}>
              Run with these inputs
            </Button>
          </PlannerGuide>
        )}
        {/* Both stay mounted: a mode keeps its answers while the other one is looked at. */}
        <div hidden={refinancing}>
          <PlannerRan
            ran={repay.ran}
            now={repay.now}
            running={repay.running !== null}
            ready={ready}
            onAgain={again}
          >
            {repay.shown !== null && (
              <MortgageResults
                {...repay.shown}
                drawing={repay.running === 'draw'}
                onDraw={repay.draw}
              />
            )}
          </PlannerRan>
        </div>
        <div hidden={!refinancing}>
          <PlannerRan
            ran={refinance.ran}
            now={refinance.now}
            running={refinance.running !== null}
            ready={ready}
            onAgain={again}
          >
            {refinance.shown !== null && <MortgageRefinanced {...refinance.shown} />}
          </PlannerRan>
        </div>
      </div>
    </div>
  );
}
