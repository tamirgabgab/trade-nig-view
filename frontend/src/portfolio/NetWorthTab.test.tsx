import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { format } from '../components/formatNumber.ts';
import { captureScenario } from '../planner/scenarioState.ts';
import { HOME_RESULT, TAX_PRESETS } from '../test/plannerHomeBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { NetWorthTab } from './NetWorthTab.tsx';

const PERFORMANCE = {
  currency: 'ILS',
  benchmark: null,
  days: ['2026-01-14', '2026-01-15', '2026-01-16'],
  value: [1000, 1100, 1210],
  invested: [1000, 1000, 1000],
  growth: [1, 1.1, 1.21],
  benchmark_growth: [null, null, null],
  periods: [],
  anchors: [],
  warnings: [],
};

const IF_SOLD = {
  as_of: '2026-01-16',
  value: 1210,
  fees: 10,
  tax: 50,
  after_tax: 1150,
  holdings: [],
  whole: ['My fund'],
  not_modelled: [],
  warnings: [],
};

/** The routes, with the home requests sent and the performance queries asked. */
function stub(scenarios = [{ name: 'Mine', revision: 1 }], sold = IF_SOLD) {
  const homes: unknown[] = [];
  const asked: string[] = [];
  stubApi({
    '/api/ledger/performance': (url) => {
      asked.push(url.search);
      return Promise.resolve(jsonResponse(PERFORMANCE));
    },
    '/api/ledger/if-sold': { body: sold },
    '/api/planner/scenarios': { body: { scenarios } },
    '/api/planner/scenarios/Mine': {
      body: { name: 'Mine', revision: 1, state: captureScenario(TAX_PRESETS) },
    },
    '/api/planner/tax-presets': { body: TAX_PRESETS },
    '/api/planner/home': (_url, init) => {
      homes.push(JSON.parse(init?.body as string));
      return Promise.resolve(jsonResponse(HOME_RESULT));
    },
  });
  return { homes, asked };
}

const today = () => within(screen.getByRole('table', { name: 'Net worth today' }));

test('net worth is the portfolio alone without a saved scenario (XY16)', async () => {
  const { homes, asked } = stub([]);
  renderWithQuery(<NetWorthTab />);
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('₪1,210.00');
  });
  // Every real account in shekels, with no benchmark to fetch.
  expect(asked).toEqual(['?currency=ILS&benchmark=']);
  expect(today().queryByRole('row', { name: /^Apartment/ })).toBeNull();
  expect(homes).toEqual([]);
});

test('the newest saved scenario adds its apartment less the mortgage from its purchase (XY16)', async () => {
  const user = userEvent.setup();
  const { homes } = stub([
    { name: 'Mine', revision: 1 },
    { name: 'Older', revision: 3 },
  ]);
  renderWithQuery(<NetWorthTab />);
  await screen.findByRole('option', { name: 'Scenario: Mine' });
  expect(screen.getByRole('combobox', { name: 'Apartment' })).toHaveValue('Mine');
  // HOME_RESULT's apartment, bought on 2026-01-15: 1,000,000 less 600,000 from that day.
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('₪401,210.00');
  });
  expect(today().getByRole('row', { name: /^Mortgage balance/ })).toHaveTextContent('−₪600,000.00');
  expect(homes).toHaveLength(1);
  await user.selectOptions(screen.getByRole('combobox', { name: 'Apartment' }), 'None');
  expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('₪1,210.00');
});

test('if all were sold today: the tax, the fees and the apartment’s costs come off (RM1)', async () => {
  const user = userEvent.setup();
  stub();
  renderWithQuery(<NetWorthTab />);
  const last = HOME_RESULT.path.filter((p) => p.date <= '2026-01-16').at(-1);
  if (last === undefined) throw new Error('no apartment on the last day');
  const costs = last.value - last.balance - last.net_worth;
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^If all were sold today/ })).toHaveTextContent(
      format(401_210 - 60 - costs, 'money', { currency: '₪' }),
    );
  });
  expect(today().getByRole('row', { name: /^Apartment’s tax/ })).toHaveTextContent(
    format(-costs, 'money', { currency: '₪' }),
  );
  await user.selectOptions(screen.getByRole('combobox', { name: 'Apartment' }), 'None');
  expect(today().getByRole('row', { name: /^If all were sold today/ })).toHaveTextContent(
    '₪1,150.00',
  );
  expect(screen.getByText(/At their whole value: My fund\./)).toBeInTheDocument();
});

test('what the losses would save is said, never added (RM1)', async () => {
  stub([], { ...IF_SOLD, tax: -80 });
  renderWithQuery(<NetWorthTab />);
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^If all were sold today/ })).toHaveTextContent(
      '₪1,200.00',
    );
  });
  expect(screen.getByText(/would save ₪80.00 of this year’s tax: not counted/)).toBeInTheDocument();
});
