import { render, screen } from '@testing-library/react';

import { parseScenario } from '../api/planner.ts';
import { SCENARIO_RESULT } from '../test/plannerCompareBody.ts';
import { PlannerScenario } from './PlannerScenario.tsx';

type Solved = (typeof SCENARIO_RESULT)['breakeven']['solved'][number];

const show = (solved: Partial<Solved>[], rents: number[] = []) => {
  const breakeven = {
    ...SCENARIO_RESULT.breakeven,
    solved: solved.map((s) => ({ loans: [], ...s })),
  };
  render(
    <PlannerScenario
      result={parseScenario({ ...SCENARIO_RESULT, breakeven })}
      names={['Apartment', 'Market']}
      rents={rents}
    />,
  );
};
const card = (label: string) => screen.getByText(label, { selector: 'dt' }).parentElement;

describe('PlannerScenario’s breakeven cards (CR1)', () => {
  it('shows every solution, and who leads on each side of them', () => {
    show([
      {
        input: 'market_return',
        solutions: [-0.3291, 0.0455],
        ranges: [
          { low: -0.5, high: -0.3291, leader: 'y' },
          { low: -0.3291, high: 0.0455, leader: 'x' },
          { low: 0.0455, high: 1, leader: 'y' },
        ],
      },
    ]);
    expect(card('Market return')).toHaveTextContent('−32.91% or 4.55% a year');
    expect(card('Market return')).toHaveTextContent(
      'Market ahead from −50.00% to −32.91%; Apartment ahead from −32.91% to 4.55%; Market ahead from 4.55% to 100.00%',
    );
    // An input the pair does not have has no card.
    expect(screen.queryByText('Mortgage rates', { selector: 'dt' })).not.toBeInTheDocument();
    expect(screen.queryByText('Rent', { selector: 'dt' })).not.toBeInTheDocument();
  });

  it('says when the two are equal at every value', () => {
    show([
      {
        input: 'appreciation',
        solutions: [],
        ranges: [{ low: -0.2, high: 0.5, leader: null }],
      },
    ]);
    expect(card('Apartment appreciation')).toHaveTextContent('Equal at every value');
  });

  it('shows two rents for each solution of two apartments', () => {
    show(
      [
        {
          input: 'rent_scale',
          solutions: [0.5, 2],
          ranges: [
            { low: 0, high: 0.5, leader: 'x' },
            { low: 0.5, high: 2, leader: 'y' },
            { low: 2, high: 20, leader: 'x' },
          ],
        },
      ],
      [4_000, 6_000],
    );
    expect(card('Rent')).toHaveTextContent(
      '₪2,000.00 and ₪3,000.00 or ₪8,000.00 and ₪12,000.00 a month',
    );
  });

  it('says that a price under the equity is bought with no loan (CR3)', () => {
    show([
      {
        input: 'price',
        solutions: [500_000],
        ranges: [
          { low: 150_000, high: 500_000, leader: 'x' },
          { low: 500_000, high: 4_500_000, leader: 'y' },
        ],
        loans: [0],
      },
    ]);
    expect(card('Apartment price')).toHaveTextContent('With no loan: all of the price is equity');
  });

  it('says the loan at each price the two are equal at (CR3)', () => {
    show([
      {
        input: 'price',
        solutions: [500_000, 1_200_000],
        ranges: [
          { low: 150_000, high: 500_000, leader: 'x' },
          { low: 500_000, high: 1_200_000, leader: 'y' },
          { low: 1_200_000, high: 4_500_000, leader: 'x' },
        ],
        loans: [0, 0.5],
      },
    ]);
    expect(card('Apartment price')).toHaveTextContent('₪500,000.00 or ₪1,200,000.00');
    expect(card('Apartment price')).toHaveTextContent(
      'A loan of 0.00% or 50.00% of the price. Apartment ahead from ₪150,000.00 to ₪500,000.00',
    );
  });
});
