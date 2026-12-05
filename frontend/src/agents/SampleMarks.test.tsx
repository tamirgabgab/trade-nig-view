import { render, screen } from '@testing-library/react';

import type { Agent } from '../api/agents.ts';
import { SampleMarks } from './SampleMarks.tsx';

// Only the fields SampleMarks reads: a full strategy is not needed to tell its kind.
const FROZEN = [
  { name: 'Trend', data_until: '2007-05-18', strategy: { kind: 'rules' } },
  { name: 'Mine', data_until: '2006-03-01', strategy: { kind: 'python' } },
] as unknown as Agent['frozen'];

describe('SampleMarks', () => {
  it('marks a strategy within its model’s data in-sample, alone without its name', () => {
    render(
      <SampleMarks
        samples={[{ strategy: 'Trend', data_until: '2007-05-18', sample: 'in_sample' }]}
        frozen={FROZEN}
      />,
    );
    expect(screen.getByText('In-sample')).toHaveAttribute(
      'title',
      'Bars up to 18/05/2007, the last day seen when its model was made: those results are not forward evidence',
    );
  });

  it('names each strategy of several, and a Python strategy’s day is its save', () => {
    render(
      <SampleMarks
        samples={[
          { strategy: 'Mine', data_until: '2006-03-01', sample: 'partly' },
          { strategy: 'Trend', data_until: '2004-12-31', sample: 'out_of_sample' },
        ]}
        frozen={FROZEN}
      />,
    );
    expect(screen.getByText('Mine: Partly in-sample')).toHaveAttribute(
      'title',
      'Bars up to 01/03/2006, the last day seen when it was saved: those results are not forward evidence',
    );
    expect(screen.getByText('Trend: Out-of-sample')).toHaveAttribute(
      'title',
      'Every bar traded is after 31/12/2004, the last day seen when its model was made',
    );
  });

  it('shows nothing before a run', () => {
    const { container } = render(<SampleMarks samples={[]} frozen={null} />);
    expect(container).toBeEmptyDOMElement();
  });
});
