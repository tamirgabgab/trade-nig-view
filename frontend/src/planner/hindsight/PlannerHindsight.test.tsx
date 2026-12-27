import { Activity } from 'react';

import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { HindsightRequest } from '../../api/hindsight.ts';
import { DEFAULT_HINDSIGHT, NEW_EVERY, useHindsightStore } from '../../store/hindsightStore.ts';
import { sanitizePersisted, usePlannerStore } from '../../store/plannerStore.ts';
import { useUiStore } from '../../store/uiStore.ts';
import { HINDSIGHT, SIDE } from '../../test/hindsightBody.ts';
import { jobRoutes, jsonResponse, renderWithQuery, stubApi } from '../../test/render.tsx';
import { HindsightResults } from './HindsightResults.tsx';
import { certainty, shown, wayRows } from './hindsightRows.ts';
import { PlannerHindsight } from './PlannerHindsight.tsx';

const START = '/api/planner/hindsight/job';
const RESULTS = '/api/planner/hindsight/jobs';
const SYMBOLS = [
  { symbol: 'XLK', display: 'XLK', name: 'Tech', type: 'etf', group: 'Sectors', exchange: 'NYSE' },
  { symbol: 'XLF', display: 'XLF', name: 'Banks', type: 'etf', group: 'Sectors', exchange: 'NYSE' },
];
const AAPL = { symbol: 'AAPL', currency: 'USD' as const, dividendYield: 0, withheld: 0 };

beforeEach(() => {
  useHindsightStore.setState({ form: DEFAULT_HINDSIGHT, colours: {} });
  usePlannerStore.setState({ ...sanitizePersisted(null) });
});

const press = (name: string) => screen.getByRole('button', { name });

describe('PlannerHindsight', () => {
  it('runs the form as a job and shows the answer, marked once an input changes', async () => {
    const user = userEvent.setup();
    let sent: HindsightRequest | null = null;
    stubApi(
      jobRoutes(START, RESULTS, HINDSIGHT, (init) => {
        sent = JSON.parse(init?.body as string) as HindsightRequest;
      }),
    );
    renderWithQuery(<PlannerHindsight hidden={false} />);
    expect(press('Run')).toBeDisabled();
    await user.type(screen.getByLabelText('Tickers to add'), 'aapl, teva.ta AAPL{Enter}');
    const chosen = screen.getByRole('list', { name: 'The stocks to choose from' });
    expect(within(chosen).getAllByRole('listitem')).toHaveLength(2);
    await user.click(press('Run'));
    expect(await screen.findByText(/^Exact: no other plan/)).toBeVisible();
    expect(useHindsightStore.getState().colours).toEqual({ AAPL: '1' });
    expect(sent).toMatchObject({
      assets: [
        { symbol: 'AAPL', currency: 'USD' },
        { symbol: 'TEVA.TA', currency: 'ILS' },
      ],
      cash: { rate_pct: 0 },
    });
    expect(screen.queryByText('The inputs changed since this run.')).toBeNull();
    await user.click(press('Remove TEVA.TA'));
    expect(screen.getByText('The inputs changed since this run.')).toBeVisible();
  });

  it('puts a refusal under its input, and an edit clears it', async () => {
    const user = userEvent.setup();
    useHindsightStore.setState({ form: { ...DEFAULT_HINDSIGHT, stocks: [AAPL] } });
    stubApi({
      [START]: () =>
        jsonResponse(
          {
            status: 422,
            title: 'x',
            detail: 'End later',
            code: 'invalid_plan',
            field: 'hindsight_end',
          },
          422,
        ),
    });
    renderWithQuery(<PlannerHindsight hidden={false} />);
    await user.click(press('Run'));
    expect(await screen.findByText('End later')).toBeVisible();
    expect(screen.getByRole('textbox', { name: 'The plan ends on' })).toBeInvalid();
    act(() => {
      useHindsightStore.getState().update({ end: '2024-01-01' });
    });
    expect(screen.queryByText('End later')).toBeNull();
  });

  it('copies the Market plan, with an Undo', async () => {
    const user = userEvent.setup();
    stubApi({});
    renderWithQuery(<PlannerHindsight hidden={false} />);
    await user.click(press('Use the Market plan’s inputs'));
    expect(press('Remove SPY')).toBeVisible();
    expect(screen.getByLabelText('Repeated amount 1')).toHaveValue(1500);
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    expect(useHindsightStore.getState().form).toEqual(DEFAULT_HINDSIGHT);
  });

  it('adds a whole group, and pasted dates or the line that is not one', async () => {
    const user = userEvent.setup();
    stubApi({ '/api/symbols': { body: SYMBOLS } });
    renderWithQuery(<PlannerHindsight hidden={false} />);
    await waitFor(() => {
      expect(screen.getByRole('option', { name: 'Sectors' })).toBeInTheDocument();
    });
    await user.selectOptions(screen.getByLabelText('Add a whole list'), 'Sectors');
    expect(useHindsightStore.getState().form.stocks.map((s) => s.symbol)).toEqual(['XLK', 'XLF']);

    await user.click(screen.getByText('Paste exact dates'));
    const box = screen.getByLabelText('Dates and amounts');
    await user.click(box);
    await user.paste('2016-02-01 500\nnext week 5');
    await user.click(press('Add these deposits'));
    expect(screen.getByText('Line 2 is not a date and an amount: next week 5')).toBeVisible();
    await user.clear(box);
    await user.paste('2014-02-01 500');
    await user.click(press('Add these deposits'));
    expect(useHindsightStore.getState().form.deposits).toEqual([
      { date: '2014-02-01', amount: 500 },
      { date: '2015-01-02', amount: 10_000 },
    ]);
  });

  it('says a long list of deposits in one line', () => {
    stubApi({});
    const deposits = Array.from({ length: 31 }, (_, k) => ({
      date: `2020-01-${String(k + 1).padStart(2, '0')}`,
      amount: 100,
    }));
    useHindsightStore.setState({ form: { ...DEFAULT_HINDSIGHT, deposits } });
    renderWithQuery(<PlannerHindsight hidden={false} />);
    expect(
      screen.getByText(/31 deposits, ₪3,100\.00 in all, from 01\/01\/2020 to 31\/01\/2020/),
    ).toBeVisible();
    expect(screen.queryByLabelText('Deposit amount 1')).toBeNull();
    // A row could not be typed in: no button for one.
    expect(press('Add deposit')).toBeDisabled();
  });

  it('holds the run while a list has no amounts, and says how one was read', async () => {
    const user = userEvent.setup();
    stubApi({});
    const every = [{ ...NEW_EVERY, start: '2020-01-01' }];
    useHindsightStore.setState({ form: { ...DEFAULT_HINDSIGHT, stocks: [AAPL], every } });
    renderWithQuery(<PlannerHindsight hidden={false} />);
    expect(press('Run')).toBeEnabled();
    await user.selectOptions(screen.getByLabelText('The amount 1'), 'One amount after another');
    expect(press('Run')).toBeDisabled();
    expect(screen.getByText('Type the amounts of repeated deposit 1.')).toBeVisible();
    const list = screen.getByLabelText('Amounts 1');
    await user.type(list, '1000,1500{Enter}');
    expect(screen.getByText('Read as ₪1,000.00, then ₪1,500.00.')).toBeVisible();
    expect(press('Run')).toBeEnabled();
    expect(list).toHaveAttribute('data-amount'); // dots while Hide amounts is on
  });
});

describe('HindsightResults', () => {
  const table = (name: string) => screen.getByRole('table', { name });

  it('puts the three ways side by side, and the way adds up', () => {
    renderWithQuery(<HindsightResults result={HINDSIGHT} />);
    const row = within(table('The final numbers')).getByRole('row', { name: /^Final sum, net/ });
    expect(
      within(row)
        .getAllByRole('cell')
        .map((c) => c.textContent),
    ).toEqual(['Final sum, net', '₪100,000.00', '₪80,000.00', '₪70,000.00']);
    const way = wayRows(HINDSIGHT.steps, SIDE);
    // Dividends moved nothing: no row.
    expect(way.map((r) => r.label)).toEqual([
      'Put in',
      'Prices',
      'The dollar',
      'Commissions',
      'Capital-gains tax',
      'The final sum, net',
    ]);
    const steps = way.slice(0, -1).reduce((sum, r) => sum + (r.amounts[0] ?? 0), 0);
    expect(steps).toBe(way.at(-1)?.amounts[0]);
  });

  it('has no column for the index when it could not be read', () => {
    renderWithQuery(<HindsightResults result={{ ...HINDSIGHT, index: null }} />);
    expect(screen.queryByRole('columnheader', { name: 'S&P 500' })).toBeNull();
  });

  it('filters what was done, and shows what changed nothing only when asked', async () => {
    const user = userEvent.setup();
    renderWithQuery(<HindsightResults result={HINDSIGHT} />);
    const kinds = () =>
      within(table('What was done, by date'))
        .getAllByRole('row')
        .slice(1)
        .map((r) => within(r).getAllByRole('cell')[1]?.textContent);
    expect(kinds()).toEqual([
      'Deposit',
      'Buy',
      'Sell',
      'To cash until 31/12/2024',
      'Stayed in cash',
      'From cash',
    ]);
    expect(screen.getByText('MSFT −5.00% by 02/01/2024')).toBeVisible();
    await user.click(screen.getByLabelText('Decisions that changed nothing'));
    expect(kinds()).toContain('Kept');
    await user.selectOptions(screen.getByLabelText('Of'), 'AAPL');
    expect(kinds()).toEqual(['Buy', 'Kept', 'Sell']);
    await user.click(screen.getByLabelText('Decisions that changed nothing'));
    await user.selectOptions(screen.getByLabelText('Show'), 'Cash');
    expect(screen.getByText('Nothing of this kind was done.')).toBeVisible();
  });

  it('a mark in the graph finds its rows whatever was filtered, and a date marks the graph', async () => {
    const user = userEvent.setup();
    renderWithQuery(<HindsightResults result={HINDSIGHT} />);
    const marked = () =>
      within(table('What was done, by date'))
        .getAllByRole('row')
        .filter((r) => r.hasAttribute('aria-current'))
        .map((r) => within(r).getAllByRole('cell')[1]?.textContent);
    await user.selectOptions(screen.getByLabelText('Show'), 'Deposits');
    const graph = screen.getByRole('img', { name: /^My money over time/ });
    const sale = graph.querySelectorAll('[data-mark="trade"]')[1];
    expect(sale).toHaveTextContent('03/01/2023: Sell AAPL, To cash');
    if (sale) fireEvent.click(sale);
    expect(screen.getByLabelText('Show')).toHaveValue('all');
    expect(marked()).toEqual(['Sell', 'To cash until 31/12/2024']);
    expect(screen.getByText(/^03\/01\/2023 · Net/)).toBeVisible();
    // From the table: the filter stays as it is.
    await user.selectOptions(screen.getByLabelText('Show'), 'Deposits');
    await user.click(screen.getByRole('button', { name: '04/01/2021' }));
    expect(screen.getByLabelText('Show')).toHaveValue('deposits');
    expect(marked()).toEqual(['Deposit']);
    expect(screen.getByText(/^04\/01\/2021 · Net/)).toBeVisible();
  });

  it('a trade on a deposit’s day is shown too, when deposits alone were (review)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<HindsightResults result={HINDSIGHT} />);
    await user.selectOptions(screen.getByLabelText('Show'), 'Deposits');
    const graph = screen.getByRole('img', { name: /^My money over time/ });
    const bought = graph.querySelector('[data-mark="trade"]');
    if (bought) fireEvent.click(bought);
    const marked = [...table('What was done, by date').querySelectorAll('tr[aria-current]')];
    expect(marked.map((r) => r.children[1]?.textContent)).toEqual(['Deposit', 'Buy']);
  });

  it('goes to the row once a click, not each time the page is shown again (review)', () => {
    const scroll = vi.spyOn(Element.prototype, 'scrollIntoView');
    const page = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <HindsightResults result={HINDSIGHT} />
      </Activity>
    );
    const { rerender } = render(page('visible'));
    const graph = screen.getByRole('img', { name: /^My money over time/ });
    const sale = graph.querySelectorAll('[data-mark="trade"]')[1];
    if (sale) fireEvent.click(sale);
    expect(scroll).toHaveBeenCalledTimes(1);
    rerender(page('hidden'));
    rerender(page('visible'));
    expect(scroll).toHaveBeenCalledTimes(1);
    if (sale) fireEvent.click(sale);
    expect(scroll).toHaveBeenCalledTimes(2);
    scroll.mockRestore();
  });

  it('says how sure the most is', () => {
    expect(certainty(true, 100, 100)).toMatch(/^Exact/);
    expect(certainty(false, 102, 100)).toBe(
      'No plan under these limits leaves more than ₪102.00, 2.00% above this one.',
    );
    expect(certainty(false, null, 100)).toMatch(/there is no bound/);
    expect(shown(HINDSIGHT.actions, { kinds: 'sales', name: '', kept: false })).toHaveLength(1);
  });
});
