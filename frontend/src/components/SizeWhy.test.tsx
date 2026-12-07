import { render, screen, within } from '@testing-library/react';

import { sizeBody } from '../test/sizeBody.ts';
import { SizeWhy } from './SizeWhy.tsx';

it('shows each limit as its arithmetic and the binding one', () => {
  render(<SizeWhy e={sizeBody().explain} decimals={2} />);
  const rows = within(screen.getByRole('table', { name: 'Limit arithmetic' })).getAllByRole('row');
  expect(rows[1]).toHaveTextContent(
    'Max loss a trade% of the account 1.00%, account $10,000.00, $ —$100.00the risk a unit, 2.5040.00 → 40',
  );
  expect(rows[3]).toHaveAttribute('aria-current', 'true');
  expect(rows[3]).toHaveTextContent('Evidence ladder (binding)cap, thin 25.00%');
  expect(rows[3]).toHaveTextContent('12.35 → 12');
});

it('names the stop where the other limit binds and where reward to risk hits the minimum', () => {
  render(<SizeWhy e={sizeBody().explain} decimals={2} />);
  const how = screen.getByRole('region', { name: 'How it is sized' });
  expect(how).toHaveTextContent(
    'with the stop at 99.01 (a risk of 0.99 a unit) the other kind would',
  );
  expect(how).toHaveTextContent('no History Run, so no Kelly and a thin ladder');
  expect(how).toHaveTextContent('with the stop at 96.67: farther, the check blocks');
});

it('shows every rule, passed ones too, with its value against its threshold', () => {
  render(<SizeWhy e={sizeBody().explain} decimals={2} />);
  const rows = within(screen.getByRole('table', { name: 'Check rules' })).getAllByRole('row');
  expect(rows[2]).toHaveTextContent('Reward to riskPass2.00>= 1.500.50');
  expect(rows[3]).toHaveTextContent('Max loss a tradeBlock$123.46<= $100.00−$23.46');
  expect(rows[4]).toHaveTextContent('Entry windowPass: a coin trades all day———');
});

it('says why there is no stop flip', () => {
  const body = sizeBody();
  const e = {
    ...body.explain,
    stop_flip: { ...body.explain.stop_flip, stop: null, why: 'no limit of the other kind is on' },
  };
  render(<SizeWhy e={e} decimals={2} />);
  expect(screen.getByRole('region', { name: 'How it is sized' })).toHaveTextContent(
    'none, no limit of the other kind is on.',
  );
});
