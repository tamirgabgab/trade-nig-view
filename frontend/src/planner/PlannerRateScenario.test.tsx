import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import {
  DEFAULT_RATE_SCENARIO,
  sanitizePersisted,
  usePlannerStore,
} from '../store/plannerStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { PlannerHomeTracks } from './PlannerHomeTracks.tsx';
import { PlannerInflation } from './PlannerInflation.tsx';

beforeEach(() => {
  usePlannerStore.setState({ ...sanitizePersisted(null) });
});

const scenario = () => usePlannerStore.getState().form.inflation.scenario;
const MACRO = [
  { id: 'boi_rate', name: 'Bank of Israel interest rate', unit: '%', time: '2026-11-24', value: 4.25,
    previous_time: null, previous: null, stale: false, error: null },
  { id: 'inflation', name: 'Inflation over 12 months', unit: '%', time: '2026-10-01', value: 2.47,
    previous_time: null, previous: null, stale: false, error: null },
]; // prettier-ignore

describe('PlannerRateScenario', () => {
  it('starts its first step from today’s rate and inflation, then takes more steps', async () => {
    const user = userEvent.setup();
    stubApi({ '/api/markets/macro': { body: MACRO } });
    renderWithQuery(<PlannerInflation />);
    await user.click(screen.getByRole('checkbox', { name: 'Use a rate and inflation scenario' }));
    await vi.waitFor(() => {
      expect(scenario().steps).toEqual([{ month: 0, rate: 4.25, inflation: 2.5 }]);
    });
    expect(scenario().on).toBe(true);
    await user.click(screen.getByRole('button', { name: 'Add a step' }));
    expect(scenario().steps[1]).toEqual({ month: 36, rate: 4.25, inflation: 2.5 });
    await user.click(screen.getByRole('button', { name: 'Remove step 2' }));
    expect(scenario().steps).toHaveLength(1);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Scenario' }), 'period');
    expect(screen.getByLabelText('Period from')).toHaveValue('01/2008'); // MM/YYYY (UX2)
    expect(scenario().kind).toBe('period');
  });

  it('keeps typed steps when it is turned on again', async () => {
    const user = userEvent.setup();
    stubApi({ '/api/markets/macro': { body: MACRO } });
    const typed = { ...DEFAULT_RATE_SCENARIO, steps: [{ month: 0, rate: 7, inflation: 6 }] };
    const { inflation } = usePlannerStore.getState().form;
    usePlannerStore.getState().update({ inflation: { ...inflation, scenario: typed } });
    renderWithQuery(<PlannerInflation />);
    await user.click(screen.getByRole('checkbox', { name: 'Use a rate and inflation scenario' }));
    expect(scenario().steps).toEqual(typed.steps);
  });

  it('locks the apartment’s Bank of Israel rate to the scenario', () => {
    const { inflation } = usePlannerStore.getState().form;
    usePlannerStore.getState().update({
      inflation: { ...inflation, scenario: { ...inflation.scenario, on: true } },
    });
    renderWithQuery(<PlannerHomeTracks />);
    const rate = screen.getByRole('combobox', { name: 'Bank of Israel rate' });
    expect(rate).toBeDisabled();
    expect(rate).toHaveDisplayValue('From the scenario');
    expect(screen.getByRole('spinbutton', { name: 'Assumed rate %' })).toBeDisabled();
  });
});
