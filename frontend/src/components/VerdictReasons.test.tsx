import { render, screen } from '@testing-library/react';

import { VerdictReasons } from './VerdictReasons.tsx';

it('writes a reason’s dates in Settings › Dates’ format (DT16)', () => {
  render(
    <VerdictReasons
      verdict={{
        passed: true,
        exit: false,
        loss: 25,
        day_risk: 25,
        correlated: 25,
        reasons: [
          {
            code: 'earnings',
            block: false,
            text: 'Earnings inside the trade: 2026-12-07, after the close',
            fix: 'Nothing to fix: a warning. Exit before 2026-12-07.',
          },
        ],
      }}
    />,
  );
  const item = screen.getByRole('listitem');
  expect(item).toHaveTextContent('Earnings inside the trade: 07/12/2026, after the close');
  expect(item).toHaveTextContent('Exit before 07/12/2026.');
  expect(item).not.toHaveTextContent('2026-12-07');
});
