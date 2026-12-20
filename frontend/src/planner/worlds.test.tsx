import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { describe, expect, it } from 'vitest';

import { DEFAULT_FORM, DEFAULT_WITHDRAW } from '../store/plannerStore.ts';
import { WITHDRAW_MANY_RESULT } from '../test/plannerWithdrawBody.ts';
import type { WithdrawManyResult } from '../api/planner.ts';
import { withdrawCrisisRows } from './crisisRows.ts';
import { PlannerWorldsFields } from './PlannerWorldsFields.tsx';
import { DEFAULT_SIMULATION, toSimulation } from './simulation.ts';
import { toWithdrawRetire, toWithdrawSimulate } from './withdraw.ts';
import { DEFAULT_WORLDS, toWorlds, type Crisis, type WorldMethod } from './worlds.ts';

const CRISES: Crisis[] = [
  {
    id: 'us-2007',
    name: '2007-09: the financial crisis',
    region: 'US',
    start: '2007-10-01',
    months: 17,
    reason: null,
  },
  {
    id: 'us-1973',
    name: '1973-74: the oil shock',
    region: 'US',
    start: '1973-01-01',
    months: 21,
    reason: 'SPY starts 01/1993: the crisis needs it from 01/1973',
  },
];

describe('TY6 in the requests', () => {
  it('sends a crisis by its window, and the rescale only with history’s methods', () => {
    const choice = { ...DEFAULT_WORLDS, crisis: 'us-2007', rescale: true };
    expect(toWorlds('bootstrap', choice)).toMatchObject({
      stress: { start: '2007-10-01', months: 17 },
      rescale_mean_pct: 7,
      rescale_vol_pct: 16,
    });
    expect(toWorlds('monte_carlo', choice)).toMatchObject({ rescale_mean_pct: null });
    expect(toWorlds('iid', DEFAULT_WORLDS).stress).toBeNull();
    // Each method's own fields only: a hidden family the API would refuse blocks nothing.
    expect(toWorlds('bootstrap', DEFAULT_WORLDS)).not.toHaveProperty('family');
    expect(toWorlds('families', DEFAULT_WORLDS)).not.toHaveProperty('regimes');
  });

  it('types a market for K2’s family only when not estimated, and none for two regimes', () => {
    const typed = { ...DEFAULT_SIMULATION, method: 'families' as const, estimate: false };
    expect(toSimulation(typed, false)).toMatchObject({ market_mean_pct: 7, market_sd_pct: 16 });
    const each = { ...typed, estimate: true, correlation: 0.3 };
    expect(toSimulation(each, false)).toMatchObject({ market_sd_pct: null, correlation: 0.3 });
    const regimes = { ...typed, method: 'regimes' as const };
    expect(toSimulation(regimes, false)).toMatchObject({
      market_mean_pct: null,
      regimes: { bull: { mean_pct: 14, sd_pct: 14, stay_pct: 98 } },
    });
    expect(toSimulation({ ...each, method: 'stationary' }, false).correlation).toBe(0);
  });

  it('gives an assumed return K2’s family as one market with its volatility typed', () => {
    const settings = {
      ...DEFAULT_WITHDRAW,
      returns: 'assumed' as const,
      many: { ...DEFAULT_WITHDRAW.many, method: 'families' as const },
    };
    expect(toWithdrawSimulate(settings, DEFAULT_FORM)).toMatchObject({
      market_mean_pct: null,
      market_sd_pct: 15,
    });
  });

  it('plays no crisis in both phases, and no uncertain mean that is not measured', () => {
    const retire = { ...DEFAULT_WITHDRAW.retire, uncertain: true };
    const withMethod = (method: WorldMethod, rescale = false) => ({
      ...DEFAULT_WITHDRAW,
      source: 'plan' as const,
      retire,
      many: { ...DEFAULT_WITHDRAW.many, method, rescale, crisis: 'us-2007' },
    });
    expect(toWithdrawRetire(withMethod('stationary'), DEFAULT_FORM)).toMatchObject({
      stress: null,
      uncertain_mean: true,
    });
    for (const odd of [withMethod('families'), withMethod('regimes'), withMethod('iid', true)]) {
      expect(toWithdrawRetire(odd, DEFAULT_FORM).uncertain_mean).toBe(false);
    }
  });
});

function Fields({ method, noCrisis }: { method: WorldMethod; noCrisis?: string }) {
  const [choice, setChoice] = useState(DEFAULT_WORLDS);
  return (
    <>
      <PlannerWorldsFields
        method={method}
        choice={choice}
        set={(changes) => {
          setChoice({ ...choice, ...changes });
        }}
        crises={CRISES}
        noCrisis={noCrisis}
      />
      <output>{JSON.stringify(toWorlds(method, choice).stress)}</output>
    </>
  );
}

describe('PlannerWorldsFields', () => {
  it('greys a crisis the plan cannot play, with why, and plays a listed one by its window', () => {
    render(<Fields method="bootstrap" />);
    const select = screen.getByRole('combobox', { name: 'A crisis first' });
    const oil = screen.getByRole('option', { name: /oil shock/ });
    expect(oil).toBeDisabled();
    expect(oil).toHaveTextContent('SPY starts 01/1993');
    fireEvent.change(select, { target: { value: 'us-2007' } });
    expect(screen.getByRole('status', { hidden: true }).textContent).toBe(
      '{"start":"2007-10-01","months":17}',
    );
    fireEvent.change(select, { target: { value: 'custom' } });
    expect(screen.getByRole('spinbutton', { name: 'Crisis months' })).toHaveValue(17);
  });

  it('shows each method’s own fields, and why both phases play no crisis', () => {
    const { unmount } = render(<Fields method="families" />);
    expect(screen.getByRole('combobox', { name: 'Family' })).toHaveValue('normal');
    expect(screen.queryByRole('spinbutton', { name: 'Jump mean %' })).toBeNull();
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Jumps a year λ' }), {
      target: { value: '2' },
    });
    expect(screen.getByRole('spinbutton', { name: 'Jump mean %' })).toBeInTheDocument();
    unmount();
    render(<Fields method="regimes" noCrisis="Both phases play no crisis first." />);
    expect(screen.getByRole('spinbutton', { name: 'Bear stays % a month' })).toHaveValue(92);
    expect(screen.queryByRole('combobox', { name: 'A crisis first' })).toBeNull();
    expect(screen.getByText('Both phases play no crisis first.')).toBeInTheDocument();
  });
});

describe('withdrawCrisisRows', () => {
  it('sets the share that lasted and what is left beside the worlds without the crisis', () => {
    const plain = WITHDRAW_MANY_RESULT as unknown as WithdrawManyResult;
    const worse = {
      ...plain,
      realizations: plain.realizations.map((r) => ({ ...r, depleted_month: 50, left_real: 0 })),
    };
    expect(withdrawCrisisRows(plain, worse)[0]).toEqual([
      'Lasts the whole plan',
      '66.67%',
      '0.00%',
    ]);
  });
});
