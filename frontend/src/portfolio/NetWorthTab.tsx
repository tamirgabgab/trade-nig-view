import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useLedgerIfSold, useLedgerPerformance } from '../api/ledger.ts';
import { runHome, taxPresets } from '../api/planner.ts';
import { fetchScenario, fetchScenarios } from '../api/scenarios.ts';
import { EquityChart } from '../components/EquityChart.tsx';
import shell from '../components/ModalShell.module.css';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import planner from '../planner/Planner.module.css';
import { parseScenarioState } from '../planner/scenarioState.ts';
import { resolveTaxes, toHomeRequest, usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import { money, netWorth } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { useTaxKey } from './useTaxKey.ts';

const ils = (v: number | null | undefined) => money(v, 'ILS');
/** No apartment, the Planner's Home tab as it stands, or a saved scenario by its name. */
const NONE = '';
const HOME_TAB = 'home:';

/** The apartment's request of a choice, or null for none (or a scenario without one). */
async function homeRequest(choice: string) {
  const presets = await taxPresets();
  if (choice === HOME_TAB) {
    const { home, saved } = usePlannerHomeStore.getState();
    const taxes = resolveTaxes(home, saved, presets);
    return taxes && toHomeRequest(home, usePlannerStore.getState().form.inflation, taxes);
  }
  const state = parseScenarioState((await fetchScenario(choice)).state);
  const slot = state.contents.a.home ? 'a' : state.contents.b.home ? 'b' : null;
  if (slot === null) return null;
  // A saved table travels in the scenario as an edit of it: no saved tables are needed.
  const taxes = resolveTaxes(state.home[slot], { purchase: {}, betterment: {} }, presets);
  return taxes && toHomeRequest(state.home[slot], state.market[slot].inflation, taxes);
}

/**
 * Net worth (XY16, answer 8): every real account's value in shekels, and with an apartment
 * picked, its value less the mortgage's balance as the Planner simulates it (a Planner
 * scenario's, or the Home tab's as it stands); and what stays if all were sold today (RM1).
 */
export function NetWorthTab() {
  const [picked, setChoice] = useState<string | null>(null);
  const zone = useDisplayTimeZone();
  const portfolio = useLedgerPerformance(null, 'ILS', '');
  const scenarios = useQuery({ queryKey: ['planner', 'scenarios'], queryFn: fetchScenarios });
  // At first the newest saved scenario's apartment, none without one.
  const choice = picked ?? scenarios.data?.[0]?.name ?? NONE;
  const homeForm = usePlannerHomeStore((s) => s.home);
  const inflation = usePlannerStore((s) => s.form.inflation);
  const home = useQuery({
    // What the run reads: the Home tab's inputs, or the scenario's revision.
    queryKey: [
      'ledger',
      'net-worth',
      choice,
      choice === HOME_TAB
        ? [homeForm, inflation]
        : scenarios.data?.find((s) => s.name === choice)?.revision,
    ],
    queryFn: async () => {
      const request = await homeRequest(choice);
      return request === null ? null : runHome(request);
    },
    enabled: choice !== NONE,
  });
  const days = portfolio.data?.days ?? [];
  const value = portfolio.data?.value ?? [];
  const path = choice === NONE ? [] : (home.data?.path ?? []);
  const total = netWorth(days, value, path);
  const last = path.filter((p) => p.date <= (days.at(-1) ?? '')).at(-1);
  const sold = useLedgerIfSold(useTaxKey());
  // The apartment sold today: its betterment tax, selling costs and early-repayment fee.
  const homeCosts = last === undefined ? 0 : last.value - last.balance - last.net_worth;
  const error = portfolio.error ?? home.error ?? sold.error;
  return (
    <div aria-label="Net worth">
      <div className={styles.bar}>
        <label className={styles.field}>
          Apartment
          <select
            className={shell.input}
            value={choice}
            onChange={(e) => {
              setChoice(e.target.value);
            }}
          >
            <option value={NONE}>None</option>
            <option value={HOME_TAB}>The Planner’s Home tab</option>
            {(scenarios.data ?? []).map((s) => (
              <option key={s.name} value={s.name}>
                Scenario: {s.name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <p className={styles.note}>
        Every real account in shekels (a Model portfolio is never in it).{' '}
        {choice === NONE
          ? 'Pick a Planner scenario (or save one) to add its apartment, less the mortgage’s balance.'
          : 'The apartment’s value and the mortgage’s balance are the Planner’s simulation of it: none before its purchase, held at its last month after its end.'}
      </p>
      {error !== null && (
        <p className={styles.error} role="alert">
          {errorText(error)}
        </p>
      )}
      {home.data === null && <p className={styles.warning}>This scenario has no apartment.</p>}
      {portfolio.data !== undefined && days.length === 0 && (
        <p className={styles.note}>No value yet: add a deposit, a trade or a balance.</p>
      )}
      {days.length > 0 && (
        <>
          <table className={planner.table} aria-label="Net worth today">
            <tbody>
              <tr>
                <th scope="row">Portfolio</th>
                <td className={styles.num}>{ils(value.at(-1))}</td>
              </tr>
              {last !== undefined && (
                <>
                  <tr>
                    <th scope="row">Apartment</th>
                    <td className={styles.num}>{ils(last.value)}</td>
                  </tr>
                  <tr>
                    <th scope="row">Mortgage balance</th>
                    <td className={styles.num}>{ils(-last.balance)}</td>
                  </tr>
                </>
              )}
              <tr>
                <th scope="row">Net worth</th>
                <td className={styles.num}>{ils(total.at(-1))}</td>
              </tr>
              {sold.data !== undefined && (
                <>
                  <tr>
                    <th scope="row">Portfolio’s tax if sold today</th>
                    <td className={styles.num}>{ils(-Math.max(sold.data.tax, 0))}</td>
                  </tr>
                  <tr>
                    <th scope="row">Portfolio’s fees if sold today</th>
                    <td className={styles.num}>{ils(-sold.data.fees)}</td>
                  </tr>
                  {last !== undefined && (
                    <tr>
                      <th scope="row">Apartment’s tax and selling costs</th>
                      <td className={styles.num}>{ils(-homeCosts)}</td>
                    </tr>
                  )}
                  <tr>
                    <th scope="row">If all were sold today</th>
                    <td className={styles.num}>
                      {ils(
                        (total.at(-1) ?? 0) -
                          sold.data.fees -
                          Math.max(sold.data.tax, 0) -
                          homeCosts,
                      )}
                    </td>
                  </tr>
                </>
              )}
            </tbody>
          </table>
          {sold.data !== undefined && (
            <>
              <p className={styles.note}>
                The tax is what selling everything today would add to this year’s, with your sales
                so far and the carried loss in it.
                {sold.data.tax < 0 &&
                  ` The losses would save ${ils(-sold.data.tax)} of this year’s tax: not counted here.`}
                {sold.data.whole.length > 0 &&
                  ` At their whole value: ${sold.data.whole.join(', ')}.`}{' '}
                {last !== undefined &&
                  'The apartment’s are the Planner’s: its betterment tax, selling costs and early repayment.'}{' '}
                An estimate, not tax advice.
              </p>
              {sold.data.warnings.map((w) => (
                <p key={w} className={styles.warning}>
                  {w}
                </p>
              ))}
            </>
          )}
          <section className={styles.section} aria-label="Net worth chart">
            <EquityChart
              time={days}
              equity={total}
              held={value}
              split={null}
              capital={value[0] ?? 1}
              height={280}
              zone={zone}
              label="Net worth (ILS)"
              heldLabel="Portfolio"
              drawdown={false}
            />
          </section>
        </>
      )}
    </div>
  );
}
