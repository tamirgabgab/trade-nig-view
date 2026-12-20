import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { WaterfallStep } from '../api/planner.ts';
import { SCENARIO_RESULT } from '../test/plannerCompareBody.ts';
import { waterfallRows } from './plannerCharts.ts';
import { PlannerWaterfall } from './PlannerWaterfall.tsx';

const STEPS = SCENARIO_RESULT.waterfall.steps as WaterfallStep[];
const NAMES = ['Apartment', 'Market'];
const readout = () =>
  screen.getByRole('figure').querySelector('figcaption > span')?.textContent ?? '';

describe('PlannerWaterfall', () => {
  it('ends every option at its end value, detailed and grouped, real and nominal', async () => {
    const user = userEvent.setup();
    const { rerender } = render(<PlannerWaterfall steps={STEPS} names={NAMES} values="real" />);
    expect(readout()).toBe('End value: Apartment ₪1,800,000.00 · Market ₪2,100,000.00');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Steps' }), 'grouped');
    expect(readout()).toBe('End value: Apartment ₪1,800,000.00 · Market ₪2,100,000.00');
    rerender(<PlannerWaterfall steps={STEPS} names={NAMES} values="nominal" />);
    expect(readout()).toBe('End value: Apartment ₪2,100,000.00 · Market ₪2,500,000.00');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Steps' }), 'detailed');
    expect(readout()).toBe('End value: Apartment ₪2,100,000.00 · Market ₪2,500,000.00');
  });

  it('adds a group’s steps up, in order, and leaves out a step that moves nothing', () => {
    expect(waterfallRows(STEPS, 'real', 'grouped')).toEqual([
      { label: 'Own money', amounts: [900_000, 0] },
      { label: 'Top-ups', amounts: [0, 900_000] },
      { label: 'Interest and indexation', amounts: [-250_000, 0] },
      { label: 'Growth', amounts: [1_300_000, 1_900_000] },
      { label: 'Taxes', amounts: [0, -400_000] },
      { label: 'Inflation', amounts: [-150_000, -300_000] },
    ]);
    // Inflation is nothing in nominal shekels: not a row.
    expect(waterfallRows(STEPS, 'nominal', 'detailed').map((r) => r.label)).not.toContain(
      'Inflation',
    );
  });

  it('reads a row under the pointer, each option’s amount signed', async () => {
    const user = userEvent.setup();
    render(<PlannerWaterfall steps={STEPS} names={NAMES} values="real" />);
    const chart = screen.getByRole('img', {
      name: 'From the money put in to the end value: Apartment, Market',
    });
    expect(within(chart).getByText('Interest')).toBeInTheDocument();
    // The hover rows follow the bars: Interest is the third.
    const rows = chart.querySelectorAll('rect[class]');
    await user.hover(rows[rows.length - 8 + 2] ?? chart);
    expect(readout()).toBe('Interest: Apartment −₪250,000.00 · Market ₪0.00');
    // A step that moves an option nothing has no bar for it.
    expect(chart.querySelectorAll('rect[data-series="Market"]')).toHaveLength(5);
  });
});
