import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { readNetWorth } from '../api/ledger.ts';
import { taxPresets } from '../api/planner.ts';
import { fetchScenario, fetchScenarios } from '../api/scenarios.ts';
import { parseScenarioState } from '../planner/scenarioState.ts';
import { resolveTaxes, toHomeRequest, usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import { usePlannerStore } from '../store/plannerStore.ts';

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
  const [picked, setChoice] = useState<string | null>(null);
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
      const home = choice === NO_APARTMENT ? null : await homeRequest(choice);
      return {
        worth: await readNetWorth({ apartment: choice, home }),
        bare: choice !== NO_APARTMENT && home === null,
      };
    },
    // Not without the apartment first and then with it.
    enabled: picked !== null || !scenarios.isPending,
    placeholderData: keepPreviousData,
  });
  return {
    choice,
    setChoice,
    scenarios: scenarios.data ?? [],
    worth: read.data?.worth,
    bare: read.data?.bare === true,
    error: read.error,
  };
}
