import { render, screen, within } from '@testing-library/react';

import { oddsBody } from '../test/oddsBody.ts';
import { OddsWhy } from './OddsWhy.tsx';

const card = () => {
  const e = oddsBody().explain;
  if (e === null) throw new Error('the body has a card');
  return e;
};

it('shows each term, the sum, the map and the break-even', () => {
  render(<OddsWhy e={card()} decimals={2} />);
  const terms = screen.getByRole('table', { name: 'Odds terms' });
  const rows = within(terms).getAllByRole('row');
  expect(rows[1]).toHaveTextContent('Intercept———−0.71');
  expect(rows[2]).toHaveTextContent('Regime (G1): Variance-ratio z1.230.990.010.01');
  expect(rows[4]).toHaveTextContent('Regime (G1): unknown nowNo—0.030.00');
  expect(rows[5]).toHaveTextContent('Log-odds, the sum———−0.69');
  const why = screen.getByRole('region', { name: 'Why this probability' });
  expect(why).toHaveTextContent('sigmoid(−0.69) = 33.43% before the calibration');
  expect(why).toHaveTextContent('against the break-even 33.33%: it reaches it');
});

it('shows what would change it, and none with no number', () => {
  render(<OddsWhy e={card()} decimals={2} />);
  const inputs = screen.getByRole('table', { name: 'Odds inputs' });
  expect(inputs).toHaveTextContent('at −0.88');
  expect(inputs).toHaveTextContent('no value in its range reaches the threshold');
  const searches = screen.getByRole('table', { name: 'Odds searches' });
  const [, close, range] = within(searches).getAllByRole('row');
  expect(close).toHaveTextContent(
    'Close, now 100.0080.12 to 124.57, to a tickbetween 97.43 and 97.42None in the range',
  );
  expect(range).toHaveTextContent('None in the rangebetween 2.35 and 2.35');
  expect(screen.getByRole('region', { name: 'What would change it' })).toHaveTextContent(
    'not a cause and not a recommendation',
  );
});
