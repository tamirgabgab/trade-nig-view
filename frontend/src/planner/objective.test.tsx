import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { parseSimulation } from '../api/planner.ts';
import { readCompare, sanitizePersisted, usePlannerStore } from '../store/plannerStore.ts';
import { SIMULATION_RESULT } from '../test/plannerCompareBody.ts';
import {
  DEFAULT_OBJECTIVE,
  OBJECTIVE_DEFAULTS,
  metShare,
  objectiveValue,
  sanitizeObjective,
  toObjective,
} from './objective.ts';
import { PlannerObjective } from './PlannerObjective.tsx';
import { PlannerSimulation } from './PlannerSimulation.tsx';

beforeEach(() => {
  usePlannerStore.setState({ ...sanitizePersisted(null) });
});

describe('the objective', () => {
  it('keeps only what the backend accepts', () => {
    expect(sanitizeObjective(null)).toEqual(OBJECTIVE_DEFAULTS);
    expect(
      sanitizeObjective({ kind: 'luck', gamma: 30, years: 2.5, penalty: 0.5, discount_pct: -3 }),
    ).toEqual({ ...OBJECTIVE_DEFAULTS, penalty: 0.5, discount_pct: -3 });
    expect(sanitizeObjective({ kind: 'slope', years: 7 })).toMatchObject({
      kind: 'slope',
      years: 7,
    });
  });

  it('sends a goal of 0 as the default goal', () => {
    expect(toObjective(DEFAULT_OBJECTIVE).goal).toBeNull();
    expect(toObjective({ ...DEFAULT_OBJECTIVE, kind: 'goal', goal: 500_000 })).toMatchObject({
      kind: 'goal',
      goal: 500_000,
    });
  });

  it('shows a goal as met or missed and a slope a year', () => {
    expect(objectiveValue('goal', 1)).toBe('Met');
    expect(objectiveValue('goal', 0)).toBe('Missed');
    expect(objectiveValue('slope', 12_000)).toBe('₪12,000.00 a year');
    expect(metShare([1, 0, 1, 1])).toBe('75.00%');
  });

  it('a scenario saved before TY0 scores the end value', () => {
    expect(readCompare({ discount: 5 }).objective).toEqual(DEFAULT_OBJECTIVE);
    expect(readCompare({ objective: { kind: 'luck', goal: -4 } }).objective).toEqual(
      DEFAULT_OBJECTIVE,
    );
    const kept = readCompare({ objective: { kind: 'consumption', gamma: 3, goal: 9 } });
    expect(kept.objective).toMatchObject({ kind: 'consumption', gamma: 3, goal: 9 });
  });
});

describe('a Planner stored before TY0', () => {
  it('follows Settings › Planner’s objective, which its forms did not have', () => {
    const simulation = { runs: 500, seed: 7, blockMonths: 12 };
    const stored = { compare: { simulation }, follows: { compare: ['simulation.runs'] } };
    const follows = sanitizePersisted(stored).follows.compare;
    expect(follows).toContain('simulation.runs');
    expect(follows).not.toContain('simulation.seed'); // stopped following before: still not
    expect(follows).toContain('objective.kind');
    // Stored with an objective, the list is as it was saved.
    const saved = { ...stored, compare: { simulation, objective: { kind: 'end_value' } } };
    expect(sanitizePersisted(saved).follows.compare).not.toContain('objective.kind');
  });
});

describe('PlannerObjective', () => {
  it('greys the income objectives in Compare and shows each objective’s own fields', async () => {
    const user = userEvent.setup();
    const { unmount } = render(<PlannerObjective compare />);
    const select = screen.getByRole('combobox', { name: 'What counts as better' });
    const option = (name: string) => within(select).getByRole('option', { name });
    expect(option('Total withdrawals')).toBeDisabled();
    expect(option('Net worth averaged over time')).toBeEnabled();
    await user.selectOptions(select, 'drawdown');
    expect(usePlannerStore.getState().compare.objective.kind).toBe('drawdown');
    expect(screen.getByRole('spinbutton', { name: 'Drawdown penalty λ' })).toBeVisible();
    unmount();
    // Withdraw has the withdrawals; the same objective is shown there.
    render(<PlannerObjective compare={false} />);
    const there = screen.getByRole('combobox', { name: 'What counts as better' });
    expect(within(there).getByRole('option', { name: 'Total withdrawals' })).toBeEnabled();
    expect(there).toHaveValue('drawdown');
  });

  it('takes the slope’s years as a whole number only', async () => {
    const user = userEvent.setup();
    usePlannerStore.getState().setCompare({ objective: { ...DEFAULT_OBJECTIVE, kind: 'slope' } });
    render(<PlannerObjective compare />);
    const years = screen.getByRole('spinbutton', { name: 'Last years' });
    await user.clear(years);
    await user.type(years, '2.5');
    await user.tab();
    expect(screen.getByText('Enter a whole number.')).toBeVisible();
    expect(usePlannerStore.getState().compare.objective.years).toBe(5);
  });

  it('says Compare scores the end value for an objective of withdrawals', () => {
    usePlannerStore.getState().setCompare({
      objective: { ...DEFAULT_OBJECTIVE, kind: 'consumption' },
    });
    render(<PlannerObjective compare />);
    expect(screen.getByText(/Compare has no withdrawals: it scores the end value/)).toBeVisible();
  });
});

describe('the simulation by the objective', () => {
  it('adds the objective as the first measure when it is not the end value', () => {
    const objective = { ...SIMULATION_RESULT.objective, kind: 'average', p_win: 0.75 };
    const result = parseSimulation({ ...SIMULATION_RESULT, objective });
    render(<PlannerSimulation result={result} names={['Apartment', 'Market']} run={1} />);
    expect(screen.getByRole('combobox', { name: 'Measure' })).toHaveValue('objective');
    expect(
      screen.getByText('P(apartment > market), by net worth averaged over time', {
        selector: 'dt',
      }).parentElement,
    ).toHaveTextContent('75.00%');
  });

  it('has no objective measure at the end value', () => {
    render(
      <PlannerSimulation
        result={parseSimulation(SIMULATION_RESULT)}
        names={['Apartment', 'Market']}
        run={1}
      />,
    );
    const measure = screen.getByRole('combobox', { name: 'Measure' });
    expect(measure).toHaveValue('wealth_real');
    expect(within(measure).queryByRole('option', { name: /objective/ })).toBeNull();
  });
});
