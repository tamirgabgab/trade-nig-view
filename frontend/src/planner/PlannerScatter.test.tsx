import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import styles from './Planner.module.css';
import { quartiles, step } from './plannerCharts.ts';
import { percent, shekels } from './plannerFormat.ts';
import { PlannerScatter } from './PlannerScatter.tsx';

const readout = () => screen.getByRole('figure').querySelector('figcaption > span')?.textContent;

describe('PlannerScatter', () => {
  it('cuts the colour measure at its quartiles, a value on an edge in the step below', () => {
    const edges = quartiles([0.04, null, 0.01, 0.03, 0.02, 0.05]);
    expect(edges).toEqual([0.02, 0.03, 0.04]);
    expect([0.01, 0.02, 0.025, 0.04, 0.05].map((v) => step(v, edges))).toEqual([0, 0, 1, 2, 3]);
  });

  it('draws a point a realization, colours it, and asks for the one clicked', async () => {
    const user = userEvent.setup();
    const onPick = vi.fn();
    const { rerender } = render(
      <PlannerScatter
        x={[100, 200, 300, 400]}
        y={[150, 150, 350, 300]}
        names={['Apartment', 'Market']}
        measure="End value, real"
        format={shekels}
        colours={[
          ['market_return', 'Market return', [0.01, null, 0.05, 0.03], percent],
          ['inflation', 'Inflation', [0.02, 0.02, 0.02, 0.02], percent],
        ]}
        item={(i) => `World ${String(i + 1)}`}
        picked={null}
        onPick={onPick}
      />,
    );
    const chart = screen.getByRole('img', {
      name: 'End value, real: Apartment across, Market up, one point each',
    });
    expect(chart.querySelectorAll('circle')).toHaveLength(4);
    // A world without a market return is grey; the highest is the strongest step.
    expect(screen.getByLabelText('World 2')).toHaveClass(styles.unknown ?? '');
    expect(screen.getByLabelText('World 3')).toHaveClass(styles.a4 ?? '');
    expect(readout()).toBe('Click a point to see its paths');
    await user.hover(screen.getByLabelText('World 3'));
    expect(readout()).toBe('World 3: Apartment ₪300.00 · Market ₪350.00 · Market return 5.00%');
    await user.click(screen.getByLabelText('World 3'));
    expect(onPick).toHaveBeenCalledWith(2);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Colour by' }), 'inflation');
    expect(screen.getByLabelText('World 2')).not.toHaveClass(styles.unknown ?? '');
    // The picked point is drawn last, ringed.
    rerender(
      <PlannerScatter
        x={[100, 200, 300, 400]}
        y={[150, 150, 350, 300]}
        names={['Apartment', 'Market']}
        measure="End value, real"
        format={shekels}
        colours={[['inflation', 'Inflation', [0.02, 0.02, 0.02, 0.02], percent]]}
        item={(i) => `World ${String(i + 1)}`}
        picked={0}
        onPick={onPick}
      />,
    );
    expect(chart.querySelectorAll('circle')[3]).toHaveAttribute('aria-label', 'World 1');
    expect(screen.getByLabelText('World 1')).toHaveClass(styles.picked ?? '');
    expect(screen.queryByRole('combobox', { name: 'Colour by' })).not.toBeInTheDocument();
  });
});
