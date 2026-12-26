import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { ConstantRequest, ScenarioRequest } from '../api/planner.ts';
import { CONSTANT_RESULT } from '../test/plannerConstantBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PlannerConstant } from './PlannerConstant.tsx';

const PLAN = { x: { market: null }, y: { market: null }, end: '2025-01-15' };

/** The section on screen; `answer` changes the response, and what was asked is returned. */
function show(answer: (asked: ConstantRequest) => object = () => ({})) {
  const asked: ConstantRequest[] = [];
  stubApi({
    '/api/planner/constant': (_url, init) => {
      const body = JSON.parse(typeof init?.body === 'string' ? init.body : '{}') as ConstantRequest;
      asked.push(body);
      return jsonResponse({ ...CONSTANT_RESULT, ...answer(body) });
    },
  });
  renderWithQuery(
    <PlannerConstant
      request={PLAN as unknown as ScenarioRequest}
      names={['Apartment', 'Market']}
    />,
  );
  return asked;
}
const card = (label: string) => screen.getByText(label, { selector: 'dt' }).parentElement;

describe('PlannerConstant', () => {
  it('starts from the plan, with every point the two are equal at', async () => {
    const asked = show();
    expect(await screen.findByLabelText('Market return')).toHaveValue('0.07');
    expect(asked).toEqual([
      { ...PLAN, values: {}, axis: 'market', tax_base: null, refinance: false, surtax: false },
    ]);
    expect(card('Apartment minus market, at these rates')).toHaveTextContent('−₪120,000.00');
    expect(card('Apartment minus market, at these rates')).toHaveTextContent('Market ahead');
    expect(card('Market return that makes them equal')).toHaveTextContent('−2.15% or 4.61%');
    expect(
      screen.getByText(
        'By market return: Market ahead from −5.00% to −2.15%; Apartment ahead from −2.15% to 4.61%; Market ahead from 4.61% to 15.00%.',
      ),
    ).toBeInTheDocument();
    const chart = screen.getByRole('img', {
      name: 'Apartment minus market by market return, at constant rates',
    });
    // The two breakevens and the value now.
    expect([...chart.querySelectorAll('circle title')].map((t) => t.textContent)).toEqual([
      'Equal at −2.15%',
      'Equal at 4.61%',
      'Now: 7.00%',
    ]);
    // The parts, each with its amount, and the plan's own number beside them.
    const parts = screen.getByRole('img', { name: /What adds up to apartment minus market/ });
    expect(parts).toHaveTextContent('Capital gains tax');
    expect(parts).toHaveTextContent('+₪80,000.00');
    expect(screen.getByText(/and −₪150,000.00 on the plan’s own paths/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Reset to the plan' })).toBeDisabled();
  });

  it('asks again for a moved slider, and Reset goes back to the plan', async () => {
    const user = userEvent.setup();
    const asked = show();
    const slider = await screen.findByLabelText('Market return');
    fireEvent.change(slider, { target: { value: '0.05' } });
    // At once beside the slider, and in the request once it stops.
    expect(slider.closest('label')).toHaveTextContent('5.00%plan 7.00%');
    expect(screen.getByLabelText('Case')).toHaveValue('moved');
    await waitFor(() => {
      expect(asked.at(-1)?.values).toEqual({ market: 0.05 });
    });
    await user.click(screen.getByRole('button', { name: 'Reset to the plan' }));
    expect(slider).toHaveValue('0.07');
    expect(screen.getByLabelText('Case')).toHaveValue('plan');
  });

  it('offers the special cases the plan has', async () => {
    const user = userEvent.setup();
    const asked = show();
    const select = await screen.findByLabelText('Case');
    expect(within(select).getAllByRole('option')).toHaveLength(6);
    await user.selectOptions(select, 'No taxes or account fees');
    await waitFor(() => {
      expect(asked.at(-1)?.values).toEqual({ betterment_tax: 0, gains_tax: 0, management_fee: 0 });
    });
    // Each case is the plan with its own inputs moved, not over the one before it.
    await user.selectOptions(select, 'The market earns the loan’s rate');
    await waitFor(() => {
      expect(asked.at(-1)?.values).toEqual({ market: (1 + 0.045 / 12) ** 12 - 1 });
    });
  });

  it('names a case only when nothing else is changed, and a case turns the rest off', async () => {
    const user = userEvent.setup();
    const asked = show();
    const select = await screen.findByLabelText('Case');
    await user.click(screen.getByLabelText('Surtax in the year of the sale'));
    expect(select).toHaveValue('moved');
    await user.selectOptions(select, 'No inflation');
    expect(select).toHaveValue('prices');
    await waitFor(() => {
      expect(asked.at(-1)).toMatchObject({ values: { inflation: 0 }, surtax: false });
    });
  });

  it('shows a moved input as the answer held it when another shortened its range', async () => {
    show((body) => ({
      axes: CONSTANT_RESULT.axes.map((a) =>
        a.id === 'equity' && body.values.price === 1_000_000 ? { ...a, high: 1_000_000 } : a,
      ),
    }));
    const equity = await screen.findByLabelText('Equity');
    fireEvent.change(equity, { target: { value: '1500000' } });
    expect(equity.closest('label')).toHaveTextContent('₪1,500,000.00');
    fireEvent.change(screen.getByLabelText('Price'), { target: { value: '1000000' } });
    await waitFor(() => {
      expect(equity.closest('label')).toHaveTextContent('₪1,000,000.00');
    });
  });

  it('has no loan’s case or refinancing without a loan', async () => {
    const without = CONSTANT_RESULT.axes.filter((a) => !['loan_rate', 'equity'].includes(a.id));
    show(() => ({ axes: without }));
    const names = within(await screen.findByLabelText('Case')).getAllByRole('option');
    expect(names.map((o) => o.textContent)).toEqual([
      'The plan',
      'No taxes or account fees',
      'No inflation',
      'The apartment grows like the market',
    ]);
    expect(screen.queryByLabelText('Refinance the loan on the way')).not.toBeInTheDocument();
  });

  it('draws the difference against another input, and adds the refinancing', async () => {
    const user = userEvent.setup();
    const asked = show((body) => ({
      axis: body.axis,
      refinance_gain: body.refinance ? 58_000 : null,
    }));
    await user.selectOptions(await screen.findByLabelText('Difference against'), 'Inflation');
    expect(await screen.findByText(/^By inflation: Market ahead/)).toBeInTheDocument();
    await user.click(screen.getByLabelText('Refinance the loan on the way'));
    await waitFor(() => {
      expect(card('The refinancing alone')).toHaveTextContent('+₪58,000.00');
    });
    await user.click(screen.getByLabelText('Surtax in the year of the sale'));
    await user.selectOptions(screen.getByLabelText('Gains tax on'), 'By the law');
    await waitFor(() => {
      expect(asked.at(-1)).toMatchObject({
        axis: 'inflation',
        refinance: true,
        surtax: true,
        tax_base: 'law',
      });
    });
  });

  it('keeps a part’s inputs while it is off, and does not count them as moved', async () => {
    const user = userEvent.setup();
    const cost = { ...CONSTANT_RESULT.axes[0], id: 'refinance_cost', group: 'Refinancing' };
    const asked = show((body) =>
      body.refinance ? { axes: [...CONSTANT_RESULT.axes, { ...cost, label: 'Cost' }] } : {},
    );
    const part = await screen.findByLabelText('Refinance the loan on the way');
    await user.click(part);
    fireEvent.change(await screen.findByLabelText('Cost'), { target: { value: '0.01' } });
    expect(screen.getByLabelText('Case')).toHaveValue('moved');
    await user.click(part);
    await waitFor(() => {
      expect(screen.getByLabelText('Case')).toHaveValue('plan');
    });
    expect(asked.at(-1)?.values).toEqual({ refinance_cost: 0.01 });
  });

  it('says why it cannot answer', async () => {
    stubApi({
      '/api/planner/constant': {
        status: 422,
        body: { detail: 'Constant rates need an asset mix' },
      },
    });
    renderWithQuery(
      <PlannerConstant
        request={PLAN as unknown as ScenarioRequest}
        names={['Apartment', 'Market']}
      />,
    );
    expect(await screen.findByRole('alert')).toHaveTextContent('Constant rates need an asset mix');
  });
});
