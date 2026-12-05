import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { EQUITY_DEFAULTS, useEquityStore } from '../store/equityStore.ts';
import { jsonResponse, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { PlannerEquity } from './PlannerEquity.tsx';

const TAX = {
  year: 2026,
  assumed: false,
  income: 50_778,
  surtax: 0,
  insurance: 29_207.56,
  total: 79_985.56,
  net: 220_014.44,
  marginal: 0.4317,
  verified: false,
};

beforeEach(() => {
  useEquityStore.setState({ ...EQUITY_DEFAULTS });
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe('PlannerEquity', () => {
  it('sets the employer’s stocks from the symbols the app has, and clears them', async () => {
    const user = userEvent.setup();
    stubApi({ '/api/symbols': { body: SYMBOLS } });
    renderWithQuery(<PlannerEquity hidden={false} />);
    const espp = screen.getByRole('combobox', { name: 'ESPP stock' });
    await waitFor(() => {
      expect(document.querySelectorAll('#planner-equity-symbols option').length).toBeGreaterThan(0);
    });
    await user.type(espp, 'zzzz{Enter}');
    expect(screen.getByRole('alert')).toHaveTextContent('zzzz is not a symbol the app has.');
    expect(useEquityStore.getState().espp).toBeNull();
    await user.clear(espp);
    await user.type(espp, 'aapl');
    await user.tab();
    expect(useEquityStore.getState().espp).toBe('AAPL');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Clear ESPP stock' }));
    expect(useEquityStore.getState().espp).toBeNull();
    expect(espp).toHaveValue('');
  });

  it('applies nothing unchecked while the app’s symbols are not there', async () => {
    const user = userEvent.setup();
    stubApi({ '/api/symbols': { status: 500, body: { detail: 'down' } } });
    renderWithQuery(<PlannerEquity hidden={false} />);
    await user.type(screen.getByRole('combobox', { name: 'ESPP stock' }), 'AAPL{Enter}');
    expect(screen.getByRole('alert')).toHaveTextContent('symbols have not loaded');
    expect(useEquityStore.getState().espp).toBeNull();
  });

  it('says nothing is unverified once the engine says so', async () => {
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/planner/income-tax': { body: { ...TAX, verified: true } },
    });
    useEquityStore.getState().update({ salary: 25_000 });
    renderWithQuery(<PlannerEquity hidden={false} />);
    expect(await screen.findByText(/income tax/)).toHaveTextContent('on ₪1,000.00 more');
    expect(screen.queryByText(/Not verified/)).not.toBeInTheDocument();
  });

  it('shows the year’s tax of the salary, and asks the engine for the year picked', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/planner/income-tax': (_url, init) => {
        sent.push(JSON.parse(init?.body as string));
        return Promise.resolve(new Response(JSON.stringify(TAX), { status: 200 }));
      },
    });
    renderWithQuery(<PlannerEquity hidden={false} />);
    expect(
      screen.getByText('Type the gross salary to see the year’s tax.', { exact: false }),
    ).toBeVisible();
    useEquityStore.getState().update({ salary: 25_000, growthPct: 10 });
    const line = await screen.findByText(/income tax/);
    expect(line).toHaveTextContent('income tax ₪50,778.00');
    expect(line).toHaveTextContent('43.17%');
    expect(screen.getByText(/Not verified/)).toBeVisible();
    const now = new Date().getFullYear();
    await waitFor(() => {
      expect(sent.at(-1)).toEqual({ salary: 300_000, year: now, points: 2.25 });
    });
    await user.selectOptions(screen.getByRole('combobox', { name: 'Tax year' }), String(now + 1));
    await waitFor(() => {
      expect(sent.at(-1)).toEqual({ salary: 330_000, year: now + 1, points: 2.25 });
    });
    expect(within(line).queryByText(/surtax/)).toBeNull();
  });

  it('keeps a run of the worlds going while another view is shown', async () => {
    const user = userEvent.setup();
    useEquityStore.setState({ espp: 'AAPL', salary: 40_000 });
    const running = () =>
      jsonResponse({ id: 'job', state: 'running', done_pct: 10, left_seconds: 5 });
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/planner/equity-worlds/job': running,
      '/api/planner/jobs/job': running,
    });
    renderWithQuery(<PlannerEquity hidden={false} />);
    await user.click(screen.getByRole('tab', { name: 'Worlds' }));
    await user.click(screen.getByRole('button', { name: 'Run the worlds' }));
    expect(await screen.findByRole('button', { name: 'Cancel' })).toBeVisible();
    await user.click(screen.getByRole('tab', { name: 'ESPP' }));
    await user.click(screen.getByRole('tab', { name: 'Worlds' }));
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Run the worlds' })).not.toBeInTheDocument();
  });
});
