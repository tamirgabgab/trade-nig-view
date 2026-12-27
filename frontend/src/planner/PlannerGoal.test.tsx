import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { GoalResult } from '../api/planner.ts';
import { sanitizePersisted, toMarketRequest, usePlannerStore } from '../store/plannerStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PlannerGoal } from './PlannerGoal.tsx';

const FOUND: GoalResult = {
  nominal: 1_100_000,
  net: 800_000,
  recurring: {
    typed: [2_000],
    added: false,
    solutions: [1.5],
    ranges: [
      { low: 0, high: 1.5, reached: false },
      { low: 1.5, high: 6, reached: true },
    ],
  },
  one_off: {
    typed: [50_000, 20_000],
    added: false,
    solutions: [2.25],
    ranges: [
      { low: 0, high: 2.25, reached: false },
      { low: 2.25, high: 9, reached: true },
    ],
  },
  rate: {
    solutions: [0.0825],
    ranges: [
      { low: -0.5, high: 0.0825, reached: false },
      { low: 0.0825, high: 1, reached: true },
    ],
  },
  reached: null,
};

const card = (label: string) => screen.getByText(label, { selector: 'dt' }).parentElement;

/** Asks for a goal of 900,000 and shows the backend's answer `found`; what was sent is returned. */
async function ask(found: GoalResult) {
  const sent: unknown[] = [];
  stubApi({
    '/api/planner/market/goal': (_url, init) => {
      sent.push(JSON.parse(init?.body as string));
      return jsonResponse(found);
    },
  });
  const user = userEvent.setup();
  renderWithQuery(
    <PlannerGoal request={toMarketRequest(usePlannerStore.getState().form)} run={1} />,
  );
  const find = screen.getByRole('button', { name: 'Find what reaches it' });
  expect(find).toBeDisabled(); // no goal yet
  const field = screen.getByRole('spinbutton', { name: 'Goal ₪ net, real' });
  await user.clear(field);
  await user.type(field, '900000');
  expect(sent).toEqual([]);
  await user.click(find);
  await screen.findByText('First day reached', { selector: 'dt' });
  return sent;
}

beforeEach(() => {
  usePlannerStore.setState({ ...sanitizePersisted(null) });
});

describe('PlannerGoal (CR3)', () => {
  it('shows each thing that reaches the goal, on the run’s own request', async () => {
    const sent = await ask(FOUND);
    expect(sent).toEqual([{ ...toMarketRequest(usePlannerStore.getState().form), goal: 900_000 }]);
    expect(card('Recurring deposits')).toHaveTextContent('₪3,000.00 each');
    expect(card('Recurring deposits')).toHaveTextContent(
      'Now ₪2,000.00; the one-off deposits stay',
    );
    expect(card('One-off deposit')).toHaveTextContent('2.25 times each');
    expect(card('One-off deposit')).toHaveTextContent('Now 2 amounts, ₪70,000.00 together');
    expect(card('Constant yearly return')).toHaveTextContent('8.25%');
    expect(card('First day reached')).toHaveTextContent('Not by the end');
    expect(card('First day reached')).toHaveTextContent('The plan ends at ₪800,000.00');
    expect(screen.getByText(/₪1,100,000.00 in shekels of the end/)).toBeVisible();
    // The goal stays with the option’s inputs, and never goes to the plan’s own run.
    expect(usePlannerStore.getState().form.goal).toBe(900_000);
    expect(toMarketRequest(usePlannerStore.getState().form)).not.toHaveProperty('goal');
  });

  it('says what is not needed, not there, or reached more than once', async () => {
    await ask({
      ...FOUND,
      recurring: null,
      one_off: {
        typed: [900_000],
        added: true,
        solutions: [0.5, 1, 2],
        ranges: [
          { low: 0, high: 0.5, reached: false },
          { low: 0.5, high: 1, reached: true },
          { low: 1, high: 2, reached: false },
          { low: 2, high: 4, reached: true },
        ],
      },
      rate: null,
      reached: '2021-03-15',
    });
    expect(screen.queryByText('Recurring deposits', { selector: 'dt' })).not.toBeInTheDocument();
    expect(card('One-off deposit')).toHaveTextContent(
      '₪450,000.00 or ₪900,000.00 or ₪1,800,000.00',
    );
    expect(card('One-off deposit')).toHaveTextContent(
      'Reached from ₪450,000.00 to ₪900,000.00 and from ₪1,800,000.00 up. On the first day',
    );
    expect(card('Constant yearly return')).toHaveTextContent('Not with this rule');
    expect(card('First day reached')).toHaveTextContent('15/03/2021');
    expect(card('First day reached')).toHaveTextContent('By the end it is back at ₪800,000.00');
  });

  it('asks again when pressed again, after an error too', async () => {
    let calls = 0;
    stubApi({
      '/api/planner/market/goal': () => {
        calls += 1;
        return calls === 1 ? jsonResponse({ title: 'Broken' }, 500) : jsonResponse(FOUND);
      },
    });
    usePlannerStore.getState().update({ goal: 900_000 });
    const user = userEvent.setup();
    renderWithQuery(
      <PlannerGoal request={toMarketRequest(usePlannerStore.getState().form)} run={1} />,
    );
    const find = screen.getByRole('button', { name: 'Find what reaches it' });
    await user.click(find);
    expect(await screen.findByRole('alert')).toBeVisible();
    await user.click(find);
    expect(await screen.findByText('First day reached', { selector: 'dt' })).toBeVisible();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(calls).toBe(2);
  });

  it('says when nothing more is needed and when nothing is enough', async () => {
    await ask({
      ...FOUND,
      recurring: {
        typed: [2_000],
        added: false,
        solutions: [],
        ranges: [{ low: 0, high: 4, reached: true }],
      },
      rate: { solutions: [], ranges: [{ low: -0.5, high: 1, reached: false }] },
    });
    expect(card('Recurring deposits')).toHaveTextContent('None needed');
    expect(card('Constant yearly return')).toHaveTextContent('Not at any value up to 100.00%');
  });
});
