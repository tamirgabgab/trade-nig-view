import { render, screen } from '@testing-library/react';

import type { FanResult } from '../api/planner.ts';
import { STUDY_RESULT } from '../test/plannerCompareBody.ts';
import { PlannerFanChart } from './PlannerFanChart.tsx';
import { PlannerOddsChart } from './PlannerOddsChart.tsx';

const FAN = STUDY_RESULT.fan as FanResult;
const readout = (figure: HTMLElement) => figure.querySelector('figcaption > span')?.textContent;

describe('PlannerFanChart', () => {
  it('draws the pair as bands around the median and another option as its median', () => {
    const [first] = FAN.bands;
    if (!first) throw new Error('The fan has no bands');
    const three: FanResult = { ...FAN, bands: [...FAN.bands, first] };
    render(<PlannerFanChart fan={three} names={['Apartment', 'Market', 'Bonds']} pair={[1, 2]} />);
    const chart = screen.getByRole('img', {
      name: 'Net worth by month, real: Apartment, Market, Bonds',
    });
    // Two bands for each of the pair, a line for every option.
    expect(chart.querySelectorAll('polygon')).toHaveLength(4);
    expect(chart.querySelectorAll('polyline')).toHaveLength(3);
    expect(
      chart.querySelector('polyline[data-series="Apartment"]')?.getAttribute('class'),
    ).toBeTruthy();
    // The last month: the pair with its middle half, the other option its median.
    expect(readout(screen.getByRole('figure'))).toBe(
      'Year 10 · Market ₪2,000,000.00 (₪1,700,000.00 to ₪2,300,000.00) · Bonds ₪1,700,000.00 (₪1,500,000.00 to ₪1,900,000.00) · Apartment ₪1,700,000.00',
    );
  });

  it('reads the odds of the last month, one line each', () => {
    render(
      <PlannerOddsChart
        title="P(best) by month"
        months={FAN.months}
        lines={[
          { name: 'Apartment: P(best)', values: FAN.best[0] ?? [], ink: 0 },
          { name: 'Market: P(best)', values: FAN.best[1] ?? [], ink: 1 },
        ]}
      />,
    );
    expect(
      screen.getByRole('img', { name: 'P(best) by month: Apartment: P(best), Market: P(best)' }),
    ).toBeVisible();
    expect(readout(screen.getByRole('figure'))).toBe(
      'Year 10 · Apartment: P(best) 33.33% · Market: P(best) 66.67%',
    );
  });
});
