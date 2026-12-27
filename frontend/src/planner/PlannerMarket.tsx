import { useRef, useState } from 'react';

import {
  assetDepths,
  runMarket,
  type AssetDepth,
  type MarketRequest,
  type MarketResult,
} from '../api/planner.ts';
import { toMarketRequest, toRequest, usePlannerStore } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { shekels } from './plannerFormat.ts';
import { PlannerTable } from './PlannerTable.tsx';
import { PlannerAssets } from './PlannerAssets.tsx';
import { PlannerAssetsTable } from './PlannerAssetsTable.tsx';
import { PlannerDeposits } from './PlannerDeposits.tsx';
import { PlannerDepositRule } from './PlannerDepositRule.tsx';
import { PlannerDepositRuleResult } from './PlannerDepositRuleResult.tsx';
import { PlannerDepositsTable } from './PlannerDepositsTable.tsx';
import { PlannerGoal } from './PlannerGoal.tsx';
import { PlannerHeading } from './PlannerHeading.tsx';
import { datesIn } from '../components/calendar.ts';
import { PlannerInflation } from './PlannerInflation.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerLinesChart } from './PlannerLinesChart.tsx';
import { PlannerOptions } from './PlannerOptions.tsx';
import { PlannerSlot } from './PlannerSlot.tsx';
import { PlannerStory } from './PlannerStory.tsx';
import { marketStory } from './plannerSentence.ts';
import { PlannerSummary } from './PlannerSummary.tsx';
import { PlannerTaxYearsTable } from './PlannerTaxYearsTable.tsx';
import { PlannerVehicles } from './PlannerVehicles.tsx';
import { PlannerVehiclesTable } from './PlannerVehiclesTable.tsx';
import { useRunBefore } from './useRunBefore.ts';
import { vehicleRows } from './vehicleRows.ts';
import { PlannerError } from './PlannerError.tsx';
import { PlannerGuide } from './PlannerGuide.tsx';
import { PlannerRan } from './PlannerRan.tsx';
import { type Ran, ranWith, runOnCtrlEnter, useRequestSources } from './plannerRun.ts';
import { ProblemContext, problemOf, type PlannerProblem } from './plannerProblem.tsx';
import { Button } from '../components/Button.tsx';
import { resetInputs } from './scenarioState.ts';
import { GROUPS } from '../store/plannerFollow.ts';
import { PlannerDefaultButtons } from './PlannerDefaultButtons.tsx';
import { PlannerPortfolioStart } from './PlannerPortfolioStart.tsx';

type Status = 'idle' | 'running' | 'checking';

/** `day` moved by `months` calendar months, clamped to the month's last day (as the backend). */
function sameDayLater(day: string, months: number): string {
  const [year = 0, month = 1, date = 1] = day.split('-').map(Number);
  const last = new Date(Date.UTC(year, month + months, 0)).getUTCDate();
  return new Date(Date.UTC(year, month - 1 + months, Math.min(date, last)))
    .toISOString()
    .slice(0, 10);
}

/** Where each of the Equity tab's deposits comes from (ES5). */
const EQUITY_KINDS: Record<MarketResult['equity_deposits'][number]['kind'], string> = {
  sold: 'A lot sold by its rule',
  end: 'A lot still held, sold before the end',
  refund: 'An ESPP refund',
};

/**
 * The planner's market side: deposits into a mix of assets, sold on one day. The inputs on the
 * left are kept in the browser; the results come from POST /api/planner/market.
 */
export function PlannerMarket({ hidden }: { hidden: boolean }) {
  const form = usePlannerStore((s) => s.form);
  const reset = usePlannerStore((s) => s.reset);
  const update = usePlannerStore((s) => s.update);
  const [status, setStatus] = useState<Status>('idle');
  const [result, setResult] = useState<MarketResult | null>(null);
  // What gave the result: an edit after it marks it (UI1).
  const [ran, setRan] = useState<Ran | null>(null);
  const [asked, setAsked] = useState<{ request: MarketRequest; run: number } | null>(null);
  const [depths, setDepths] = useState<AssetDepth[] | null>(null);
  const inputs = useRef<HTMLFormElement>(null);
  useRequestSources();
  const s = result?.summary;
  const before = useRunBefore(
    s === undefined || ran === null
      ? null
      : {
          key: ran.key,
          values: [s.net_value, s.net_gain, s.xirr_net, s.net_value_real],
          rate: result?.usd_ils_last ?? null,
        },
  );
  // The error, with the inputs it was for: an edit, a reset or the other option clears it.
  const [failed, setFailed] = useState<{ problem: PlannerProblem; form: typeof form } | null>(null);
  const error = failed?.form === form ? failed.problem : null;

  const start = (next: Status, work: () => Promise<void>) => {
    setStatus(next);
    setFailed(null);
    work()
      .catch((cause: unknown) => {
        setFailed({ problem: problemOf(cause), form });
        // Never an error above the results of an earlier, different request.
        setResult(null);
        setDepths(null);
      })
      .finally(() => {
        setStatus('idle');
      });
  };
  const run = () => {
    start('running', async () => {
      const request = toMarketRequest(form);
      const of = ranWith(request);
      setResult(await runMarket(request));
      setRan(of);
      setAsked((last) => ({ request, run: (last?.run ?? 0) + 1 }));
      setDepths(null);
    });
  };
  const check = () => {
    start('checking', async () => {
      setDepths(await assetDepths(toRequest(form).assets));
    });
  };

  // A fix moves the date(s) and waits for Run: the user sees what changed first.
  const apply = (field: string, day: string) => {
    if (field === 'sell') update({ end: day });
    if (field === 'deposits') {
      update({
        deposits: form.deposits.map((d) =>
          d.date !== '' && d.date < day ? { ...d, date: day } : d,
        ),
        // A moved series drops the payments before the fix, so it still ends when it did.
        recurring: form.recurring.map((r) => {
          if (r.start === '' || r.start >= day) return r;
          let skipped = 0;
          while (skipped < r.count && sameDayLater(r.start, skipped * r.everyMonths) < day) {
            skipped += 1;
          }
          return { ...r, start: day, count: Math.max(1, r.count - skipped) };
        }),
      });
    }
  };

  const assets = depths ?? result?.assets ?? null;
  const along = (pick: (point: MarketResult['path'][number]) => number) =>
    (result?.path ?? []).map((point) => ({ date: point.date, value: pick(point) }));

  return (
    <div
      className={styles.page}
      role="tabpanel"
      id="planner-panel-market"
      aria-labelledby="planner-tab-market"
      hidden={hidden}
    >
      <ProblemContext value={{ problem: error, apply }}>
        <form
          id="planner-market"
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
          <h1 className={styles.title}>Planner: market account</h1>
          <PlannerSlot />
          <PlannerPortfolioStart target="market" />
          <PlannerAssets />
          <PlannerDeposits />
          <PlannerDepositRule />
          <PlannerOptions />
          <PlannerVehicles />
          <PlannerInflation />
          <div className={styles.actions}>
            <Button variant="primary" type="submit" disabled={status !== 'idle'}>
              {status === 'running' ? 'Running…' : 'Run'}
            </Button>
            <Button disabled={status !== 'idle'} onClick={check}>
              {status === 'checking' ? 'Checking…' : 'Check data history'}
            </Button>
            <Button
              onClick={() => {
                resetInputs(reset);
              }}
            >
              Reset inputs
            </Button>
          </div>
          {/* The taxes, the inflation and the funds' terms of a new plan (DEF8). */}
          <PlannerDefaultButtons target="form" group={GROUPS.market} />
        </form>
      </ProblemContext>
      <div className={styles.results} aria-live="polite" aria-busy={status !== 'idle'}>
        {error !== null && <PlannerError problem={error} shown={['deposits', 'sell']} />}
        {assets === null && (
          <PlannerGuide
            answers="What the deposits on the left would be worth on the day everything is sold, after fees and tax, in shekels."
            steps={[
              'Pick the assets and their weights. “Check data history” shows how far back each ticker goes.',
              'Enter the deposits, one-off, recurring or both, and the day everything is sold.',
              'Run: the net value, its yearly return, and what each deposit became.',
            ]}
          >
            <Button type="submit" form="planner-market" disabled={status !== 'idle'}>
              Run with these inputs
            </Button>
          </PlannerGuide>
        )}
        <PlannerRan
          ran={result !== null && depths === null ? ran : null}
          now={() => toMarketRequest(form)}
          running={status !== 'idle'}
          onAgain={() => inputs.current?.requestSubmit()}
        >
          {result !== null && depths === null && (
            <>
              <PlannerStory
                tab="market"
                sentence={marketStory(result)}
                warnings={result.warnings}
                assumptions={result.assumptions}
              />
              <PlannerSummary
                summary={result.summary}
                before={before}
                end={result.path.at(-1)?.date}
                rate={result.usd_ils_last}
                fxSource={result.fx_source}
              />
              <PlannerLearn page="xirr">Yearly return (XIRR)</PlannerLearn>
              <PlannerLinesChart
                title="The account along the plan"
                lines={[
                  { name: 'Value', path: along((p) => p.value) },
                  { name: 'Deposited', path: along((p) => p.deposited) },
                  { name: 'Value, real', path: along((p) => p.real) },
                ]}
                note={`Before the costs and the tax of the sale. Real: in shekels of the first deposit’s day.${
                  result.deposit_rule?.kind === 'dip'
                    ? ' The money still waiting in cash is not drawn: the lines are of what was bought.'
                    : ''
                }`}
              />
              {asked !== null && <PlannerGoal {...asked} />}
              {result.deposit_rule != null && (
                <>
                  <PlannerDepositRuleResult result={result.deposit_rule} />
                  <PlannerLearn page="deposit-rules">Deposit rules</PlannerLearn>
                </>
              )}
            </>
          )}
          {assets !== null && (
            <>
              <h2 className={styles.heading}>Data history</h2>
              <PlannerAssetsTable assets={assets} />
              {result !== null && depths === null && (
                <p className={styles.note}>
                  The earliest day a plan with this mix can start: {datesIn(result.earliest_start)}.
                  {result.fx_market_from !== null &&
                    ` USD/ILS is Yahoo’s market rate from ${result.fx_market_from}.`}
                </p>
              )}
            </>
          )}
          {result !== null && depths === null && result.equity_deposits.length > 0 && (
            <>
              <h2 className={styles.heading}>Deposits from the Equity tab</h2>
              <PlannerTable
                label="Deposits from the Equity tab"
                columns={[
                  ['Date', (row) => datesIn(row.date)],
                  ['From', (row) => EQUITY_KINDS[row.kind]],
                  ['Amount', (row) => shekels(row.amount)],
                ]}
                rows={result.equity_deposits}
              />
            </>
          )}
          {result !== null && depths === null && result.vehicles.length > 0 && (
            <>
              <PlannerHeading
                csv="savings vehicles"
                rows={vehicleRows(result)}
                fields={[
                  'vehicle',
                  'deposited',
                  'above',
                  'value',
                  'tax',
                  'fees',
                  'net_value',
                  'xirr_net',
                  'difference',
                  'locked_until',
                ]}
              >
                Savings vehicles
              </PlannerHeading>
              <PlannerLearn page="savings-vehicles">Savings vehicles</PlannerLearn>
              <div
                className={styles.scroll}
                tabIndex={0}
                role="region"
                aria-label="Savings vehicles"
              >
                <PlannerVehiclesTable rows={vehicleRows(result)} />
              </div>
            </>
          )}
          {result !== null && depths === null && result.years.length > 0 && (
            <>
              <PlannerHeading
                csv="tax years"
                rows={result.years}
                fields={[
                  'year',
                  'gains',
                  'losses',
                  'set_off',
                  'taxable',
                  'tax',
                  'unpaid',
                  'dividends',
                  'dividend_tax',
                  'foreign_tax',
                  'against_dividends',
                  'refund',
                  'carried',
                ]}
              >
                Tax by year
              </PlannerHeading>
              <PlannerLearn page="tax-years">Tax by year</PlannerLearn>
              <div className={styles.scroll} tabIndex={0} role="region" aria-label="Tax by year">
                <PlannerTaxYearsTable years={result.years} />
              </div>
            </>
          )}
          {result !== null && depths === null && (
            <>
              <PlannerHeading
                csv="deposits"
                rows={result.deposits}
                fields={
                  result.years.length > 0
                    ? ['date', 'amount', 'value', 'proceeds', 'gross_gain']
                    : ['date', 'amount', 'value', 'proceeds', 'gross_gain', 'tax', 'net_gain']
                }
              >
                Deposits ({result.deposits.length})
              </PlannerHeading>
              <PlannerDepositsTable deposits={result.deposits} yearly={result.years.length > 0} />
            </>
          )}
        </PlannerRan>
      </div>
    </div>
  );
}
