import { render, screen, within } from '@testing-library/react';

import type { ScenarioResult } from '../api/planner.ts';
import { SCENARIO_RESULT } from '../test/plannerCompareBody.ts';
import { PlannerRanking } from './PlannerRanking.tsx';

const NAMES = ['Apartment', 'Market B', 'Apartment and account'];
const RUN_Z = { ...SCENARIO_RESULT.x, wealth: 2_300_000, wealth_real: 2_100_000 };
const RUN = {
  ...SCENARIO_RESULT,
  options: [...SCENARIO_RESULT.options, RUN_Z],
  objective: {
    ...SCENARIO_RESULT.objective,
    kind: 'average',
    all: [1_200_000, 1_400_000, 1_400_000],
  },
} as unknown as ScenarioResult;

const cells = (row: HTMLElement) =>
  within(row)
    .getAllByRole('cell')
    .map((c) => c.textContent);

describe('PlannerRanking', () => {
  it('ranks the plan as entered by the objective, a tie sharing its place', () => {
    render(<PlannerRanking names={NAMES} kind="average" run={RUN} />);
    const table = screen.getByRole('table', { name: 'Every option' });
    const [, ...rows] = within(table).getAllByRole('row');
    expect(rows.map((r) => cells(r)[0])).toEqual([
      'A: Apartment',
      'B: Market B',
      'C: Apartment and account',
    ]);
    expect(cells(rows[0] ?? table)).toEqual([
      'A: Apartment',
      '₪2,100,000.00',
      '₪1,800,000.00',
      '₪1,200,000.00',
      '3',
    ]);
    // B and C tie at the top: both first.
    expect(cells(rows[1] ?? table).at(-1)).toBe('1');
    expect(cells(rows[2] ?? table).at(-1)).toBe('1');
    expect(screen.getByText(/not A and B alone/)).toBeInTheDocument();
  });

  it('leaves out the objective’s column when the objective is the end value', () => {
    render(<PlannerRanking names={NAMES} kind="end_value" run={RUN} />);
    const table = screen.getByRole('table', { name: 'Every option' });
    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((h) => h.textContent),
    ).toEqual(['Option', 'End value', 'End value, real', 'Place']);
  });

  it('shows over the worlds each option’s chance to be best and to beat each other one', () => {
    const ranking = {
      best: [0.2, 0.3, 0.5],
      beats: [
        [0.5, 0.4, 0.25],
        [0.6, 0.5, 0.45],
        [0.75, 0.55, 0.5],
      ],
      medians: [1_000_000, 1_100_000, 1_200_000],
    };
    render(<PlannerRanking names={NAMES} kind="end_value" ranking={ranking} over="worlds" />);
    const table = screen.getByRole('table', { name: 'Every option ranked' });
    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((h) => h.textContent),
    ).toEqual(['Option', 'P(best)', 'Median, end value', 'Beats A', 'Beats B', 'Beats C']);
    const [, , , third] = within(table).getAllByRole('row');
    expect(cells(third ?? table)).toEqual([
      'C: Apartment and account',
      '50.00%',
      '₪1,200,000.00',
      '75.00%',
      '55.00%',
      '—',
    ]);
    expect(screen.getByText(/share of the worlds/)).toBeInTheDocument();
  });

  it('shows nothing without a run or a ranking', () => {
    const { container } = render(<PlannerRanking names={NAMES} kind="end_value" />);
    expect(container).toBeEmptyDOMElement();
  });
});
