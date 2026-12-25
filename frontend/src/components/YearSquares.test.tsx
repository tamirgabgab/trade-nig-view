import { render, screen } from '@testing-library/react';

import { calendarYears, MS_PER_DAY } from './dayReturns.ts';
import { YearSquares } from './YearSquares.tsx';

function draw(dates: readonly string[]) {
  const grid = calendarYears(dates.map((d) => ({ day: Date.parse(d) / MS_PER_DAY })));
  const year = grid?.years[0];
  if (grid == null || year === undefined) throw new Error('no days');
  render(
    <YearSquares
      year={year}
      rows={grid.rows}
      sundayFirst={grid.sundayFirst}
      full={0.02}
      label="Days"
      value={() => 0.01}
      title={() => 'a day'}
      months={Array.from({ length: 12 }, () => 0.1)}
    />,
  );
  const x = (name: string) => Number(screen.getByText(name).getAttribute('x'));
  return { x, width: Number(screen.getByRole('img').getAttribute('width')) };
}

/** The room a month's name and return take. */
const LABEL = 50;

describe('the year of squares', () => {
  it('keeps the months’ labels apart when the days begin late in a month', () => {
    const { x } = draw(['2026-01-30', '2026-02-02', '2026-03-02']);
    expect(x('Feb') - x('Jan')).toBeGreaterThanOrEqual(LABEL);
    expect(x('Mar') - x('Feb')).toBeGreaterThanOrEqual(LABEL);
  });

  it('keeps the last month’s label inside the chart', () => {
    const { x, width } = draw(['2026-12-30', '2026-12-31']);
    expect(x('Dec') + LABEL).toBeLessThanOrEqual(width);
  });
});
