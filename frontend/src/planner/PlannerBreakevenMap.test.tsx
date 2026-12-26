import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { BreakevenMap } from '../api/planner.ts';
import styles from './Planner.module.css';
import { PlannerBreakevenMap } from './PlannerBreakevenMap.tsx';
import { lineParts, shadeOf } from './plannerCharts.ts';

const cell = (nominal: number, real: number, objective: number | null = null) => ({
  nominal,
  real,
  objective,
});
const MAP: BreakevenMap = {
  appreciations: [-0.02, 0, 0.02],
  market_returns: [0, 0.05],
  cells: [
    [cell(-100, -80), cell(0, 0), cell(200, 160)],
    [cell(-400, -320), null, cell(50, 40)],
  ],
  line: [0, null],
  solutions: [[0], []],
  objective: 'end_value',
  today: { appreciation: 0.2, market_return: 0.03 },
  warnings: [],
  assumptions: [],
};
const NAMES = ['Apartment', 'Market'] as const;
const readout = () => screen.getByRole('figure').querySelector('figcaption > span')?.textContent;

describe('PlannerBreakevenMap', () => {
  it('shades a difference by its side in four steps of the largest, grey at zero', () => {
    expect(shadeOf(0, 400)).toBe(styles.even);
    expect(shadeOf(1, 400)).toBe(styles.a1);
    expect(shadeOf(200, 400)).toBe(styles.a2);
    expect(shadeOf(201, 400)).toBe(styles.a3);
    expect(shadeOf(400, 400)).toBe(styles.a4);
    expect(shadeOf(-400, 400)).toBe(styles.b4);
    expect(shadeOf(-1, 400)).toBe(styles.b1);
  });

  it('breaks the equal line on a row without one', () => {
    expect(lineParts([0.01, 0.02, null, 0.03], [0, 0.01, 0.02, 0.03])).toEqual([
      [
        [0.01, 0],
        [0.02, 0.01],
      ],
      [[0.03, 0.03]],
    ]);
  });

  it('reads a cell in the values chosen, and puts today’s point off the map on its edge', async () => {
    const user = userEvent.setup();
    const { rerender } = render(<PlannerBreakevenMap map={MAP} names={NAMES} values="real" />);
    const chart = screen.getByRole('img', {
      name: 'Breakeven map: Apartment minus market by appreciation across and market return up',
    });
    const cells = chart.querySelectorAll('[clip-path] rect');
    expect(cells).toHaveLength(6);
    // The largest real difference is 320: 160 is the second blue step, −320 the last orange.
    expect(cells[2]).toHaveClass(styles.a2 ?? '');
    expect(cells[3]).toHaveClass(styles.b4 ?? '');
    expect(cells[1]).toHaveClass(styles.even ?? '');
    await user.hover(cells[2] ?? chart);
    expect(readout()).toBe(
      'Appreciation 2.00%, market return 0.00%: Apartment minus market +₪160.00',
    );
    rerender(<PlannerBreakevenMap map={MAP} names={NAMES} values="nominal" />);
    expect(readout()).toBe(
      'Appreciation 2.00%, market return 0.00%: Apartment minus market +₪200.00',
    );
    await user.hover(cells[4] ?? chart);
    expect(readout()).toBe('Appreciation 0.00%, market return 5.00%: the plan cannot run here');
    // One part of the line (the second row has none): a halo and the line.
    expect(chart.querySelectorAll('polyline')).toHaveLength(2);
    expect(screen.getByText(/Its point is off the map: it is drawn on the edge/)).toBeVisible();
    expect(screen.getByText('Apartment ahead, up to ₪400.00')).toBeVisible();
  });

  it('marks every point of a row on which the two are equal more than once', () => {
    const twice: BreakevenMap = { ...MAP, line: [0, null], solutions: [[0], [-0.01, 0.01]] };
    render(<PlannerBreakevenMap map={twice} names={NAMES} values="real" />);
    const line = screen
      .getByRole('img', { name: /^Breakeven map/ })
      .querySelector(`g.${styles.evenLine ?? ''}`);
    expect(line?.querySelectorAll('circle')).toHaveLength(2);
    expect(screen.getByText(/equal more than once, each is a dot/)).toBeVisible();
  });

  it('compares by the objective when it is not the end value, whatever the values', () => {
    const scored: BreakevenMap = {
      ...MAP,
      objective: 'average',
      cells: [
        [cell(-100, -80, 5), cell(0, 0, 0), cell(200, 160, -10)],
        [null, null, null],
      ],
      today: null,
    };
    render(<PlannerBreakevenMap map={scored} names={NAMES} values="nominal" />);
    const cells = screen
      .getByRole('img', { name: /^Breakeven map/ })
      .querySelectorAll('[clip-path] rect');
    expect(cells[0]).toHaveClass(styles.a2 ?? '');
    expect(cells[2]).toHaveClass(styles.b4 ?? '');
    expect(screen.queryByText(/the dot is the plan as typed/)).not.toBeInTheDocument();
  });
});
