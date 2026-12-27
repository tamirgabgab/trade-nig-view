import { Activity } from 'react';

import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { HindsightRequest } from '../../api/hindsight.ts';
import {
  DEFAULT_HINDSIGHT,
  NEW_EVERY,
  toHindsight,
  useHindsightStore,
} from '../../store/hindsightStore.ts';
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

describe('HindsightLimits (MX4)', () => {
  const MSFT = { ...AAPL, symbol: 'MSFT' };
  const open = (changes: Partial<typeof DEFAULT_HINDSIGHT.limits> = {}) => {
    stubApi({});
    useHindsightStore.setState({
      form: {
        ...DEFAULT_HINDSIGHT,
        stocks: [AAPL, MSFT],
        limits: { ...DEFAULT_HINDSIGHT.limits, ...changes },
      },
    });
    renderWithQuery(<PlannerHindsight hidden={false} />);
    return userEvent.setup();
  };
  const form = () => useHindsightStore.getState().form;

  it('a range for every stock, and one of its own for one of them', async () => {
    const user = open();
    await user.selectOptions(
      screen.getByLabelText('How the money is split'),
      'Each stock within a range',
    );
    const room = 'At most 80.00% can be in stocks: the rest stays in cash.';
    expect(screen.getByText(room)).toBeInTheDocument();
    const most = screen.getByLabelText('Each stock at most %');
    await user.clear(most);
    await user.type(most, '60');
    expect(screen.queryByText(/the rest stays in cash/)).toBeNull();
    const own = screen.getByLabelText('MSFT at least %');
    await user.clear(own);
    await user.type(own, '20');
    expect(screen.getByLabelText('AAPL at most %')).toHaveDisplayValue('60');
    expect(toHindsight(form()).limits).toMatchObject({
      split: 'range',
      least_pct: 0,
      most_pct: 60,
      shares: [{ symbol: 'MSFT', least_pct: 20, most_pct: null }],
      keep: 'money',
    });
    fireEvent.click(screen.getByText('Same range for every stock'));
    expect(toHindsight(form()).limits.shares).toEqual([]);
  });

  it('my own weights add up, and what is left stays in cash', async () => {
    const user = open();
    await user.selectOptions(screen.getByLabelText('How the money is split'), 'My own weights');
    expect(press('Run')).toBeDisabled();
    expect(screen.getByText('Give a stock a weight.')).toBeVisible();
    fireEvent.click(screen.getByText('Split evenly'));
    expect(screen.getByText(/^100\.00% in stocks, 0\.00% stays in cash/)).toBeInTheDocument();
    const share = screen.getByLabelText('AAPL weight %');
    await user.clear(share);
    await user.type(share, '70');
    expect(screen.getByText('The weights are more than 100% together.')).toBeVisible();
    await user.clear(share);
    await user.type(share, '30');
    expect(press('Run')).toBeEnabled();
    await user.selectOptions(
      screen.getByLabelText('The weights are kept'),
      'On a switch day, when a weight is off by too much',
    );
    expect(screen.getByLabelText('Off by more than, % of the account')).toHaveDisplayValue('5');
    expect(toHindsight(form()).limits).toMatchObject({
      split: 'fixed',
      keep: 'band',
      band_pct: 5,
      shares: [
        { symbol: 'AAPL', weight_pct: 30 },
        { symbol: 'MSFT', weight_pct: 50 },
      ],
    });
  });

  it('disables what does not go with another limit, and says what to change', async () => {
    const user = open();
    const counted = screen.getByLabelText('Limit the switches');
    expect(counted).toBeEnabled();
    fireEvent.click(counted);
    const most = screen.getByLabelText('Switches at most, each of the whole account');
    expect(most).toHaveDisplayValue('3');
    const stocks = screen.getByLabelText('Different stocks at most');
    expect(stocks).toBeDisabled();
    expect(
      screen.getByText(
        'The number of switches already limits the stocks. To change this, untick “Limit the switches”.',
      ),
    ).toBeInTheDocument();
    const split = screen.getByLabelText('How the money is split');
    const option = (name: string | RegExp, of = split) => {
      const found = [...of.querySelectorAll('option')].find((o) => o.textContent.match(name));
      if (found === undefined) throw new Error(`No option ${String(name)}`);
      return found;
    };
    expect(option('My own weights')).toBeDisabled();
    expect(option('All of it in the best stock')).toBeEnabled();
    expect(screen.getByLabelText('Hold at least (months)')).toBeDisabled();
    expect(option(/^On the best days/, screen.getByLabelText('Decide'))).toBeDisabled();
    fireEvent.click(counted);
    expect(stocks).toBeEnabled();
    expect(option('My own weights')).toBeEnabled();
    // A few stocks: a range may stand beside them, with no least share.
    await user.clear(stocks);
    await user.type(stocks, '2');
    await user.selectOptions(split, 'Each stock within a range');
    expect(screen.getByLabelText('Each stock at least %')).toBeDisabled();
    expect(option(/^Of the whole account/, screen.getByLabelText('The range is'))).toBeDisabled();
  });

  it('two limits never hold each other, and the run waits for one to change (review)', async () => {
    // A least share of an earlier range, and then a number of stocks.
    const user = open({ leastShare: 10, stocks: 3 });
    await user.selectOptions(
      screen.getByLabelText('How the money is split'),
      'Each stock within a range',
    );
    const least = screen.getByLabelText('Each stock at least %');
    expect(least).toBeEnabled();
    expect(screen.getByLabelText('Different stocks at most')).toBeEnabled();
    expect(press('Run')).toBeDisabled();
    expect(screen.getByText(/one of the few: change one of the two limits/)).toBeVisible();
    await user.clear(least);
    await user.type(least, '0');
    expect(press('Run')).toBeEnabled();
    expect(least).toBeDisabled();
  });

  it('a range is of each purchase when one of the whole account cannot be (review)', async () => {
    const user = open({ keep: 'always', least: 12 });
    const split = screen.getByLabelText('How the money is split');
    await user.selectOptions(split, 'Each stock within a range');
    expect(split).toHaveValue('range');
    expect(form().limits.keep).toBe('money');
  });

  it('the best days instead of a calendar, or a standing order on it', async () => {
    const user = open();
    const pick = (label: string, option: string) =>
      user.selectOptions(screen.getByLabelText(label), option);
    await pick('Decide', 'On the best days, some months apart');
    expect(screen.queryByLabelText('Buy')).toBeNull();
    await pick('Switch', 'Never: hold to the end');
    expect(toHindsight(form())).toMatchObject({
      limits: { apart_months: 12 },
      switch: { every_months: 0 },
    });
    await pick('Decide', 'On a calendar');
    expect(toHindsight(form()).limits.apart_months).toBe(0);
    await pick('A deposit between two decisions', 'Buys at once what the last one chose');
    expect(toHindsight(form()).limits.standing).toBe(true);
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

  it('has the plan without the limits beside it, and the weights (MX4)', async () => {
    const user = userEvent.setup();
    const result = {
      ...HINDSIGHT,
      answer: 'found' as const,
      exact: false,
      bound: null,
      without: { ...SIDE, final: 150_000 },
      weights: [
        { name: 'AAPL', share: 0.75 },
        { name: 'Cash', share: 0.25 },
      ],
      line: { ...HINDSIGHT.line, without: [49_900, 70_000, 80_000, 120_000, 130_000, 150_000] },
    };
    const { rerender } = render(<HindsightResults result={result} />);
    const heads = () =>
      within(table('The final numbers'))
        .getAllByRole('columnheader')
        .map((h) => h.textContent);
    expect(heads()).toEqual(['Measure', 'Best weights', 'No limit', 'Equal split', 'S&P 500']);
    const row = within(table('The final numbers')).getByRole('row', { name: /^Final sum, net/ });
    expect(within(row).getAllByRole('cell')[2]).toHaveTextContent('₪150,000.00');
    const shares = within(screen.getByRole('list', { name: 'The weights' }));
    expect(shares.getAllByRole('listitem').map((x) => x.textContent)).toEqual([
      'AAPL 75.00%',
      'Cash 25.00%',
    ]);
    // Its line is drawn when asked for.
    const graph = screen.getByRole('img', { name: /^My money over time/ });
    expect(graph.querySelector('[data-series="No limit"]')).toBeNull();
    await user.click(screen.getByLabelText('No limit'));
    expect(graph.querySelector('[data-series="No limit"]')).not.toBeNull();
    expect(screen.getByText(/the best fixed weights found leave/)).toBeVisible();
    // The best days stand beside the calendar.
    const { limits } = toHindsight({
      ...DEFAULT_HINDSIGHT,
      limits: { ...DEFAULT_HINDSIGHT.limits, bestDays: true },
    });
    rerender(
      <HindsightResults result={{ ...result, weights: null, answer: 'range' }} limits={limits} />,
    );
    expect(heads()).toContain('Every 12 months');
    // The user's own shares are no ceiling.
    rerender(<HindsightResults result={{ ...result, answer: 'given' }} />);
    expect(heads()).toContain('Your weights');
    expect(screen.getByText(/It is the past, not a forecast/)).toBeVisible();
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
    expect(certainty(HINDSIGHT)).toMatch(/^Exact/);
    expect(certainty({ ...HINDSIGHT, answer: 'range', bound: 102_000 })).toBe(
      'No plan under these limits leaves more than ₪102,000.00, 2.00% above this one.',
    );
    const found = { ...HINDSIGHT, answer: 'found' as const, bound: null };
    expect(certainty(found)).toMatch(/there is no bound/);
    const weights = [{ name: 'AAPL', share: 1 }];
    expect(certainty({ ...found, weights })).toMatch(/^The best mix found/);
    expect(certainty({ ...found, weights, answer: 'given' })).toMatch(/nothing was searched/);
    expect(shown(HINDSIGHT.actions, { kinds: 'sales', name: '', kept: false })).toHaveLength(1);
  });
});
