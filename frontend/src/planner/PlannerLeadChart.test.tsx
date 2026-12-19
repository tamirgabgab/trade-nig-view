import { render, screen } from '@testing-library/react';

import { parseScenario } from '../api/planner.ts';
import { SCENARIO_RESULT } from '../test/plannerCompareBody.ts';
import { PlannerLeadChart } from './PlannerLeadChart.tsx';

const RESULT = parseScenario(SCENARIO_RESULT);
const POINTS = RESULT.average.points;

function chart(lead = RESULT.lead, points = POINTS) {
  render(
    <PlannerLeadChart points={points} lead={lead} names={['Apartment', 'Market']} discount={0.1} />,
  );
  return screen.getByRole('img', { name: 'End value by exit month: Apartment and Market' });
}

describe('PlannerLeadChart', () => {
  it('draws both options and the forced sale of the one with an apartment', () => {
    const svg = chart();
    const series = [...svg.querySelectorAll('polyline')].map((line) => line.dataset['series']);
    expect(series).toEqual(['Apartment, forced sale at −10.00%', 'Apartment', 'Market']);
    const titles = [...svg.querySelectorAll('title')].map((t) => t.textContent);
    expect(titles).toContain('Apartment after 80 months (15/09/2021): ₪1,700,000.00');
    expect(titles).toContain('Market after 120 months (15/01/2025): ₪2,500,000.00');
    expect(titles).toContain(
      'Apartment, forced sale at −10.00% after 40 months (15/05/2018): ₪800,000.00',
    );
    // A value scale beside the lines: the points themselves only show under the pointer.
    expect(screen.getByText('₪2,000,000.00')).toBeInTheDocument();
    // Named at the lines' ends and in the legend, not by colour alone.
    expect(screen.getAllByText('Apartment').length).toBeGreaterThan(0);
    expect(screen.getByText('Apartment, forced sale at −10.00%')).toBeInTheDocument();
  });

  it('marks the month from which the leader stays ahead', () => {
    chart();
    expect(screen.getByText('Market leads from month 120')).toBeInTheDocument();
  });

  it('marks whole years, or months on a short plan, and the discount as it was typed', () => {
    const { unmount } = render(
      <PlannerLeadChart points={POINTS} lead={RESULT.lead} names={['A', 'B']} discount={0.075} />,
    );
    // 120 months: every other year, never half a year.
    expect(screen.getByText('Year 2')).toBeInTheDocument();
    expect(screen.queryByText(/^Year \d+\.\d/)).not.toBeInTheDocument();
    expect(screen.getByText('A, forced sale at −7.50%')).toBeInTheDocument();
    unmount();
    const short = POINTS.map((p, i) => ({ ...p, months: 12 * (i + 1) }));
    render(
      <PlannerLeadChart points={short} lead={RESULT.lead} names={['A', 'B']} discount={0.1} />,
    );
    expect(screen.getByText('Month 10')).toBeInTheDocument();
    expect(screen.queryByText(/^Year/)).not.toBeInTheDocument();
  });

  it('keeps the two names apart when the options end together', () => {
    const close = POINTS.map((p) => ({ ...p, y: p.x * 1.001 }));
    render(
      <PlannerLeadChart
        points={close}
        lead={RESULT.lead}
        names={['Apartment and account', 'Market']}
        discount={0}
      />,
    );
    const at = (name: string) =>
      Number(
        screen
          .getAllByText(name)
          .find((el) => el.tagName === 'text')
          ?.getAttribute('y'),
      );
    expect(Math.abs(at('Apartment and account') - at('Market'))).toBeGreaterThanOrEqual(14);
  });

  it('has no forced-sale line without an apartment, and no mark without a leader', () => {
    const bare = POINTS.map((p) => ({ ...p, x_forced: null }));
    const svg = chart({ leader: null, since_months: null, x_share: 0.5, step_months: 40 }, bare);
    expect(svg.querySelectorAll('polyline')).toHaveLength(2);
    expect(screen.queryByText(/leads from/)).not.toBeInTheDocument();
  });
});
