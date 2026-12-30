import { useQuery } from '@tanstack/react-query';

import { readNetWorth } from '../api/ledger.ts';
import { taxPresets } from '../api/planner.ts';
import { fetchScenario, fetchScenarios } from '../api/scenarios.ts';
import { parseScenarioState } from '../planner/scenarioState.ts';
import { resolveTaxes, toHomeRequest, usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';

/** No apartment, the Planner's Apartment tab as it stands, or a saved scenario by its name. */
export const NO_APARTMENT = '';
export const HOME_TAB = 'home:';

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

/** The net worth by its parts (DH4), with the apartment chosen as the Planner simulates it (XY16's
 *  Net worth, RM5's Stress). `bare`: the choice is a scenario with no apartment. */
export function useNetWorth() {
  const picked = usePortfolioScope((s) => s.apartment);
  const scenarios = useQuery({ queryKey: ['planner', 'scenarios'], queryFn: fetchScenarios });
  // At first the newest saved scenario's apartment, none without one.
  const choice = picked ?? scenarios.data?.[0]?.name ?? NO_APARTMENT;
  const homeForm = usePlannerHomeStore((s) => s.home);
  const inflation = usePlannerStore((s) => s.form.inflation);
  const read = useQuery({
    // What the run reads: the Apartment tab's inputs, or the scenario's revision.
    queryKey: [
      'ledger',
      'net-worth',
      choice,
      choice === HOME_TAB
        ? [homeForm, inflation]
        : scenarios.data?.find((s) => s.name === choice)?.revision,
    ],
    queryFn: async () => {
      let problem: unknown = null;
      try {
        const home = choice === NO_APARTMENT ? null : await homeRequest(choice);
        if (home !== null) {
          const worth = await readNetWorth({ apartment: choice, home });
          return { worth, bare: false, problem };
        }
      } catch (e) {
        problem = e; // an apartment that cannot be computed leaves the rest
      }
      return {
        worth: await readNetWorth({ apartment: choice, home: null }),
        bare: choice !== NO_APARTMENT && problem === null,
        problem,
      };
    },
    // Not without the apartment first and then with it.
    enabled: picked !== null || !scenarios.isPending,
    // The same choice's while its inputs change, never another apartment's under this one's name.
    placeholderData: (kept, query) => (query?.queryKey[2] === choice ? kept : undefined),
  });
  return {
    choice,
    setChoice: (apartment: string) => {
      usePortfolioScope.setState({ apartment });
    },
    scenarios: scenarios.data ?? [],
    worth: read.data?.worth,
    bare: read.data?.bare === true,
    /** What is here is not the last word: it is being read again, or that failed. */
    stale: read.isFetching || read.isError,
    error: read.error ?? (read.data?.problem as Error | null | undefined) ?? null,
  };
}
