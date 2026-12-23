import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useSettingsStore } from '../store/settingsStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { RiskTab } from './RiskTab.tsx';

const RISK = {
  level: 0.95,
  covered: 10_000,
  riskless: 3000,
  periods: 252,
  start: '2025-06-02',
  end: '2026-06-01',
  var_normal: 0.02,
  es_normal: 0.025,
  var_historical: 0.021,
  es_historical: 0.03,
  lines: [],
  excluded: [],
  checks: [],
  checked: null,
  us_assets: null,
  idle_cash: { ils: 0, usd: 0, weight: 0, rate: null, earns: null },
  note: null,
  warnings: [],
};
const tested = (method: string, more: object = {}) => ({
  method,
  periods: 1000,
  broken: 52,
  expected: 50,
  kupiec: 0.77,
  christoffersen: null,
  z2: -0.1,
  z2_p: 0.3,
  verdict: 'holds',
  together: false,
  deep: false,
  ...more,
});
const walked = (ahead: string, normal: object = {}) => ({
  ahead,
  start: '2000-01-03',
  end: '2026-06-01',
  measured: 0.9,
  stood_in: 0.4,
  tested: [tested('normal', normal), tested('historical')],
});
const ahead = (name: string, v: number) => ({
  ahead: name,
  covered: 12_000,
  var_normal: v,
  es_normal: v * 1.3,
  var_historical: v * 1.1,
  es_historical: v * 1.5,
  periods: 518,
  start: '2024-06-03',
  stood_in: name === 'month' ? 3000 : 0,
});
const VAR = {
  level: 0.95,
  ahead: [ahead('week', 0.04), ahead('month', 0.08)],
  missing: ['Pension'],
  today: [
    walked('day', { deep: true, z2_p: 0.001 }),
    walked('week', { verdict: 'low', broken: 80 }),
    walked('month', { verdict: 'few', periods: 48, broken: 1, expected: 2.4 }),
  ],
  was: [],
  warnings: [],
};

function stub(body: object = VAR, risk: object = RISK) {
  const asked: string[] = [];
  stubApi({
    '/api/ledger/risk': { body: risk },
    '/api/ledger/var': (url) => {
      asked.push(url.search);
      return Promise.resolve(jsonResponse(body));
    },
  });
  return asked;
}

test('a day, a week and a month, each with how it did on the past', async () => {
  const asked = stub();
  renderWithQuery(<RiskTab />);
  const numbers = within(await screen.findByRole('table', { name: 'VaR and ES' }));
  await numbers.findByRole('row', { name: /A month Normal/ });
  const rows = numbers.getAllByRole('row').slice(1);
  expect(rows).toHaveLength(6);
  expect(rows[0]).toHaveTextContent('A dayNormal2.00%2.50%₪200.00₪250.00Holds; ES too low');
  expect(rows[2]).toHaveTextContent('A weekNormal4.00%5.20%₪480.00₪624.00Too low');
  expect(rows[4]).toHaveTextContent('A monthNormal8.00%10.40%₪960.00₪1,248.00Too few to tell');
  const failed = within(screen.getByRole('list', { name: 'Tests that failed' }));
  expect(failed.getAllByRole('listitem').map((x) => x.textContent)).toEqual([
    'With today’s holdings, a day (Normal): the losses beyond the VaR were deeper than the ES.',
    'With today’s holdings, a week (Normal): the VaR has been too low, broken 80 times of 1,000, 50 expected.',
  ]);
  expect(screen.getByText(/Not in them/)).toHaveTextContent(
    /A month from 518 .* \(25\.00% of it on a stand-in's prices\)\. Not in them: Pension\./,
  );

  const past = within(screen.getByRole('table', { name: "Today's holdings on the past" }));
  expect(past.getAllByRole('row')[3]).toHaveTextContent('1,00080500.770—0.300Too low');
  expect(screen.getByText(/Measured: 90\.00%/)).toHaveTextContent('40.00% moved by a stand-in');
  expect(screen.getByText(/Not enough yet/)).toBeVisible();
  expect(asked).toEqual(['?past=long']);
  await userEvent.click(screen.getByRole('radio', { name: 'Last 1,000 days' }));
  await waitFor(() => {
    expect(asked.at(-1)).toBe('?past=recent');
  });
});

test('the day stands alone until the past is read, and with too short a one', async () => {
  stub({ ...VAR, ahead: [], missing: [], today: [] });
  renderWithQuery(<RiskTab />);
  const numbers = within(await screen.findByRole('table', { name: 'VaR and ES' }));
  expect(numbers.getAllByRole('row')).toHaveLength(3);
  expect(await screen.findByText('Not enough history to test it.')).toBeVisible();
  expect(numbers.getAllByRole('row')[1]).toHaveTextContent('₪250.00—');
  expect(screen.queryByRole('list', { name: 'Tests that failed' })).toBeNull();
});

test('one alert when neither can be read', async () => {
  const refused = () => Promise.resolve(jsonResponse({ detail: 'No rate' }, 422));
  stubApi({ '/api/ledger/risk': refused, '/api/ledger/var': refused });
  renderWithQuery(<RiskTab />);
  expect(await screen.findByRole('alert')).toHaveTextContent('No rate');
});

test('the week and the month say what they rest on, and the level, with no VaR of a day', async () => {
  stub(VAR, { ...RISK, var_normal: null, es_normal: null, note: 'Too little history.' });
  renderWithQuery(<RiskTab />);
  const numbers = within(await screen.findByRole('table', { name: 'VaR and ES' }));
  expect(numbers.getAllByRole('row')).toHaveLength(5);
  expect(screen.getByText(/one period in 20/)).toBeVisible();
  expect(screen.getByText(/Not in them: Pension/)).toHaveTextContent("on a stand-in's prices");
});

test('a past that cannot be tested says so, and the other one can be chosen again', async () => {
  const user = userEvent.setup();
  stubApi({
    '/api/ledger/risk': { body: RISK },
    '/api/ledger/var': (url) =>
      Promise.resolve(
        url.search.includes('recent')
          ? jsonResponse({ detail: 'No rate' }, 422)
          : jsonResponse(VAR),
      ),
  });
  renderWithQuery(<RiskTab />);
  await screen.findByRole('table', { name: "Today's holdings on the past" });
  await user.click(screen.getByRole('radio', { name: 'Last 1,000 days' }));
  expect(await screen.findByText('It could not be tested.')).toBeVisible();
  await user.click(screen.getByRole('radio', { name: 'Since 2000' }));
  expect(await screen.findByRole('table', { name: "Today's holdings on the past" })).toBeVisible();
});

test('the Hybrid estimator says it is Ledoit-Wolf here (RM11)', async () => {
  const said = /Hybrid estimator of Settings › Quant is Ledoit-Wolf here/;
  stub();
  renderWithQuery(<RiskTab />);
  await screen.findByText(/A day from/);
  expect(screen.queryByText(said)).toBeNull();
  act(() => {
    useSettingsStore.setState((s) => ({ quant: { ...s.quant, cov_estimator: 'hybrid' } }));
  });
  expect(await screen.findByText(said)).toBeVisible();
});
