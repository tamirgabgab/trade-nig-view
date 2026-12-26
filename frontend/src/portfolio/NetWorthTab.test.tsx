import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { format } from '../components/formatNumber.ts';
import { localToday } from '../components/lessonsView.ts';
import { captureScenario } from '../planner/scenarioState.ts';
import { closeExplain, useExplainStore } from '../store/explainStore.ts';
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
  value: 1210,
  fees: 10,
  tax: 50,
  after_tax: 1150,
  holdings: [],
  whole: ['My fund'],
  not_modelled: [],
  warnings: [],
};

const NO_SHARES = {
  awards: [] as unknown[],
  value: 0,
  unvested_value: 0,
  tax: 0,
  after_tax: 0,
  warnings: [] as string[],
};

/** The routes, with the home requests sent and the performance queries asked. */
function stub(
  scenarios = [{ name: 'Mine', revision: 1 }],
  sold = IF_SOLD,
  employer = NO_SHARES,
  performance = PERFORMANCE,
) {
  const homes: unknown[] = [];
  const asked: string[] = [];
  stubApi({
    '/api/ledger/performance': (url) => {
      asked.push(url.search);
      return Promise.resolve(jsonResponse(performance));
    },
    '/api/ledger/if-sold': { body: sold },
    '/api/ledger/employer': { body: employer },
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
  stub([], { ...IF_SOLD, tax: -80, after_tax: 1200 });
  renderWithQuery(<NetWorthTab />);
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^If all were sold today/ })).toHaveTextContent(
      '₪1,200.00',
    );
  });
  expect(screen.getByText(/would save ₪80.00 of this year’s tax: not counted/)).toBeInTheDocument();
});

test('the employer’s vested shares are in, before and after their tax; the rest is beside it (RM10)', async () => {
  stub([], IF_SOLD, {
    awards: [{}],
    value: 400,
    unvested_value: 300,
    tax: 150,
    after_tax: 250,
    warnings: ['ACME has no price'],
  });
  renderWithQuery(<NetWorthTab />);
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('₪1,610.00');
  });
  const shows = async (name: RegExp, text: string) => {
    expect(await today().findByRole('row', { name })).toHaveTextContent(text);
  };
  await shows(/^Employer’s shares, vested/, '₪400.00');
  await shows(/^Employer’s shares’ tax/, '−₪150.00');
  await shows(/^If all were sold today/, '₪1,400.00');
  await shows(/not vested yet, not counted/, '₪300.00');
  expect(screen.getByText('ACME has no price')).toBeInTheDocument();
  expect(screen.getByText(/The chart is without the employer’s shares/)).toBeInTheDocument();
});

test('the employer’s shares are there with no account of value yet (RM10)', async () => {
  const none = { ...PERFORMANCE, days: [], value: [], invested: [], growth: [] };
  const sold = { ...IF_SOLD, value: 0, fees: 0, tax: 0, after_tax: 0, whole: [] };
  const shares = { ...NO_SHARES, awards: [{}], value: 400, tax: 150, after_tax: 250 };
  stub([{ name: 'Mine', revision: 1 }], sold, shares, none);
  renderWithQuery(<NetWorthTab />);
  // With the apartment as it is today.
  const last = HOME_RESULT.path.filter((p) => p.date <= localToday()).at(-1);
  if (last === undefined) throw new Error('no apartment today');
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent(
      format(last.value - last.balance + 400, 'money', { currency: '₪' }),
    );
  });
  expect(today().getByRole('row', { name: /^Portfolio ₪/ })).toHaveTextContent('₪0.00');
  expect(screen.queryByRole('region', { name: 'Net worth chart' })).toBeNull();
  expect(screen.queryByText(/No value yet/)).toBeNull();
});

test('the tax and the fees explain the number their row shows, a saving as 0 (WV8)', async () => {
  const user = userEvent.setup();
  stub([], { ...IF_SOLD, tax: -500, after_tax: 1200 });
  renderWithQuery(<NetWorthTab />);
  const cell = async (name: RegExp) =>
    (await screen.findByRole('row', { name })).querySelector('[data-explained]') as HTMLElement;
  await user.keyboard('{Alt>}');
  await user.click(await cell(/^Portfolio’s tax/));
  expect(useExplainStore.getState().shown?.of).toMatchObject({
    value: 0,
    parts: [{ value: -500, ask: { number: 'tax' } }],
  });
  await user.click(await cell(/^Portfolio’s fees/));
  expect(useExplainStore.getState().shown).toMatchObject({ of: { number: 'fees' }, value: 10 });
  expect(await cell(/^Portfolio’s fees/)).toHaveTextContent(/^₪10.00$/);
  expect(screen.getByRole('row', { name: /^Portfolio’s fees/ })).toHaveTextContent('−₪10.00');
  await user.keyboard('{/Alt}');
  closeExplain();
});

test('no tax at all is explained by the tax itself, not by losses (WV8)', async () => {
  stub([], { ...IF_SOLD, tax: 0 });
  renderWithQuery(<NetWorthTab />);
  const row = await screen.findByRole('row', { name: /^Portfolio’s tax/ });
  expect(row).toHaveTextContent(/₪0.00$/);
  fireEvent.click(row.querySelector('[data-explained]') as HTMLElement, { altKey: true });
  expect(useExplainStore.getState().shown?.of).toEqual({ number: 'tax' });
  closeExplain();
});
