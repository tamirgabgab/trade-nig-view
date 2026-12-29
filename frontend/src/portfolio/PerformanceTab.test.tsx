import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { setAmountsHidden } from '../components/formatNumber.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { BasketDialog } from './BasketDialog.tsx';
import { PerformanceTab } from './PerformanceTab.tsx';
import { PricesDialog } from './PricesDialog.tsx';

const FUND = { id: 3, name: 'Study fund', currency: 'ILS', kind: 'study_fund' } as const;
const PERFORMANCE = {
  currency: 'ILS',
  benchmark: 'SPXTR',
  days: ['2026-01-01', '2026-01-02', '2026-01-03'],
  value: [1000, 1100, 1210],
  invested: [1000, 1000, 1000],
  growth: [1, 1.1, 1.21],
  benchmark_growth: [1, 1.05, 1.1],
  periods: [
    {
      name: 'Since start',
      start: '2026-01-01',
      end: '2026-01-03',
      twr: 0.21,
      twr_yearly: null,
      mwr: 1.5,
      benchmark: 0.1,
      benchmark_yearly: null,
      profit: 210,
      prices: 150,
      dollar: 60,
    },
  ],
  falls: [
    {
      start: '2026-01-01',
      trough: '2026-01-02',
      recovery: null,
      depth: -0.125,
      benchmark: -0.04,
      days_down: 1,
      days_to_recover: null,
      days: 2,
    },
  ],
  below_peak: -0.03,
  anchors: [
    {
      account_id: 3,
      day: '2026-01-03',
      balance: 1210,
      estimate: 1100,
      currency: 'ILS',
      gap: 0.1,
      anchored: true,
    },
  ],
  warnings: ['ZZZ: no price, counted at its cost'],
};

let sent: { method: string; path: string; body: unknown }[] = [];
let asked: string[] = [];

beforeEach(() => {
  sent = [];
  asked = [];
  stubApi({
    '/api/ledger/performance': (url) => {
      asked.push(url.search);
      return jsonResponse(PERFORMANCE);
    },
    '/api/ledger/baskets/3': (url, init) => {
      sent.push({
        method: init?.method ?? 'GET',
        path: url.pathname,
        body: typeof init?.body === 'string' ? JSON.parse(init.body) : null,
      });
      return Promise.resolve(new Response(null, { status: 204 }));
    },
    '/api/ledger/prices': { body: { 'XYZ.TA': [{ day: '2026-03-02', price: 12.5 }] } },
    '/api/ledger/prices/XYZ.TA': (url, init) => {
      sent.push({
        method: init?.method ?? 'GET',
        path: `${url.pathname}${url.search}`,
        body: typeof init?.body === 'string' ? JSON.parse(init.body) : null,
      });
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('The Performance tab (XY13)', () => {
  it('says how far it is from its peak and lists the falls beside the benchmark (DH0)', async () => {
    renderWithQuery(<PerformanceTab account={3} accounts={[FUND]} />);
    const falls = await screen.findByRole('region', { name: 'Deepest falls' });
    expect(within(falls).getByLabelText('Below the peak')).toHaveTextContent(
      'Now −3.00% from its peak. The deepest fall was −12.50%, from 01/01/2026 to 02/01/2026.',
    );
    const row = within(falls).getAllByRole('row')[1];
    expect(row).toHaveTextContent('01/01/202602/01/2026not yet−12.50%−4.00%1not yet2');
  });

  it('shows the returns, the split in shekels, the balances and the warnings through format', async () => {
    renderWithQuery(<PerformanceTab account={3} accounts={[FUND]} />);
    const table = await screen.findByRole('table', { name: 'Returns by period' });
    const row = within(table).getAllByRole('row')[1];
    expect(row).toHaveTextContent('Since start');
    expect(row).toHaveTextContent('21.00%');
    expect(row).toHaveTextContent('150.00%');
    expect(row).toHaveTextContent('10.00%');
    expect(row).toHaveTextContent('₪210.00');
    expect(row).toHaveTextContent('₪150.00');
    expect(row).toHaveTextContent('₪60.00');
    const balances = screen.getByRole('table', { name: 'Balances against the value' });
    expect(balances).toHaveTextContent('Study fund');
    expect(balances).toHaveTextContent('The new value');
    expect(screen.getByText('ZZZ: no price, counted at its cost')).toBeInTheDocument();
    expect(asked[0]).toBe('?currency=ILS&benchmark=%5ESP500TR&account_id=3');
  });

  it('draws a benchmark listed after the start from its first close', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/ledger/performance': { body: { ...PERFORMANCE, benchmark_growth: [null, 1, 1.1] } },
    });
    renderWithQuery(<PerformanceTab account={3} accounts={[FUND]} />);
    await screen.findByRole('table', { name: 'Returns by period' });
    await user.click(screen.getByRole('radio', { name: 'Growth' }));
    expect(
      screen.getByRole('img', { name: /SPXTR \(from 02\/01\/2026\) at 110\.00/ }),
    ).toBeInTheDocument();
  });

  it('asks again in dollars, without the split, and for the benchmark typed', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PerformanceTab account={null} accounts={[FUND]} />);
    await screen.findByRole('table', { name: 'Returns by period' });
    expect(screen.getByText(/Every real account together/)).toBeInTheDocument();
    await user.click(screen.getByRole('radio', { name: 'USD' }));
    await waitFor(() => {
      expect(asked.at(-1)).toBe('?currency=USD&benchmark=%5ESP500TR');
    });
    const field = screen.getByRole('textbox', { name: 'Benchmark' });
    await user.clear(field);
    await user.type(field, '^ta125.ta{Enter}');
    await waitFor(() => {
      expect(asked.at(-1)).toBe('?currency=USD&benchmark=%5ETA125.TA');
    });
    expect(screen.getByText(/is a price index/)).toBeInTheDocument();
  });
});

describe('Day by day (WV5)', () => {
  const YEARS = {
    ...PERFORMANCE,
    days: ['2023-05-03', '2025-12-31', '2026-01-01', '2026-01-02', '2026-01-05'],
    value: [1000, 1000, 1010, 989.8, 1484.7],
    invested: [1000, 1000, 1000, 1000, 1000],
    growth: [1, 1, 1.01, 0.9898, 1.4847],
    benchmark_growth: [1, 1, 1, 1, 1],
    anchors: [{ ...PERFORMANCE.anchors[0], day: '2026-01-05' }],
  };
  const section = () => screen.findByRole('region', { name: 'Day by day' });

  it('opens a day by a click or by its date, and keeps the picked year (WV6)', async () => {
    const user = userEvent.setup();
    useUiStore.setState(useUiStore.getInitialState());
    stubApi({ '/api/ledger/performance': { body: YEARS } });
    const shown = renderWithQuery(<PerformanceTab account={3} accounts={[FUND]} />);
    const days = await section();
    const square = within(days)
      .getByText(/^02\/01\/2026: −2/)
      .closest('rect');
    if (square === null) throw new Error('no square');
    await user.click(square);
    expect(useUiStore.getState()).toMatchObject({ view: 'day', pageTabs: { day: '2026-01-02' } });
    await user.type(within(days).getByRole('textbox', { name: 'Open a day' }), '31/12/2025{Enter}');
    expect(useUiStore.getState().pageTabs.day).toBe('2025-12-31');
    // Back from the day: the tab is drawn anew, on the year it was left on.
    await user.selectOptions(within(days).getByRole('combobox', { name: 'Year' }), '2025');
    shown.unmount();
    renderWithQuery(<PerformanceTab account={3} accounts={[FUND]} />);
    expect(within(await section()).getByRole('combobox', { name: 'Year' })).toHaveValue('2025');
  });

  it('shows the newest year and the others by the picker', async () => {
    const user = userEvent.setup();
    stubApi({ '/api/ledger/performance': { body: YEARS } });
    renderWithQuery(<PerformanceTab account={3} accounts={[FUND]} />);
    const days = await section();
    // The day of the balance is framed, said, and not the best.
    expect(days).toHaveTextContent(
      'Days up 1, down 1; best +1.00% on 01/01/2026, worst −2.00% on 02/01/2026',
    );
    expect(days).toHaveTextContent('A framed day had a balance typed in');
    expect(
      within(days).getByText(
        '05/01/2026: +50.00% (+₪494.90), with what a balance typed on this day corrected',
      ),
    ).toBeInTheDocument();
    expect(within(days).getByRole('img', { name: /By month: Jan \+48\.47%$/ })).toBeInTheDocument();
    expect(
      within(days)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['2026', '2025', '2023']);
    await user.selectOptions(within(days).getByRole('combobox', { name: 'Year' }), '2023');
    expect(days).toHaveTextContent('No day moved');
    expect(days).not.toHaveTextContent('A framed day');
  });

  it('says that only a typed balance moved a fund with no basket', async () => {
    stubApi({
      '/api/ledger/performance': {
        body: {
          ...YEARS,
          days: ['2025-12-30', '2025-12-31'],
          value: [50_000, 61_000],
          invested: [50_000, 50_000],
          growth: [1, 1.22],
          benchmark_growth: [1, 1],
          anchors: [{ ...PERFORMANCE.anchors[0], day: '2025-12-31' }],
        },
      },
    });
    renderWithQuery(<PerformanceTab account={3} accounts={[FUND]} />);
    expect(await section()).toHaveTextContent('Only a day with a typed balance moved.');
  });

  it('hides a day’s amount with Hide amounts, and keeps its percent', async () => {
    setAmountsHidden(true);
    stubApi({ '/api/ledger/performance': { body: YEARS } });
    renderWithQuery(<PerformanceTab account={3} accounts={[FUND]} />);
    expect(within(await section()).getByText(/^01\/01\/2026: /)).toHaveTextContent(
      '01/01/2026: +1.00% (••••)',
    );
    setAmountsHidden(false);
  });
});

describe('The basket and the prices (XY13)', () => {
  it('saves a basket that adds up to 100 with the fund’s fee to start from', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    renderWithQuery(<BasketDialog account={FUND} basket={undefined} onClose={onClose} />);
    const dialog = screen.getByRole('dialog', { name: 'Basket of Study fund' });
    expect(
      within(dialog).getByRole('spinbutton', { name: 'Management fee a year (%)' }),
    ).toHaveValue(0.55);
    await user.type(within(dialog).getByRole('textbox', { name: 'Security 1' }), 'SPY');
    const weight = within(dialog).getByRole('spinbutton', { name: 'Weight of security 1 (%)' });
    await user.clear(weight);
    await user.type(weight, '70');
    const save = within(dialog).getByRole('button', { name: 'Save basket' });
    expect(save).toBeDisabled();
    expect(dialog).toHaveTextContent('must add up to 100%');
    const cash = within(dialog).getByRole('spinbutton', { name: 'Cash (%)' });
    await user.clear(cash);
    await user.type(cash, '30');
    await user.click(save);
    await waitFor(() => {
      expect(onClose).toHaveBeenCalled();
    });
    expect(sent[0]).toEqual({
      method: 'PUT',
      path: '/api/ledger/baskets/3',
      body: {
        members: [{ symbol: 'SPY', weight: 70 }],
        cash: 30,
        fee_balance: 0.55,
        fee_deposit: 0,
        hedged: 0,
      },
    });
  });

  it('adds and removes a typed price', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PricesDialog symbol="XYZ.TA" currency="ILS" onClose={vi.fn()} />);
    const dialog = screen.getByRole('dialog', { name: 'Prices of XYZ.TA' });
    expect(await within(dialog).findByText('₪12.50')).toBeInTheDocument();
    await user.type(within(dialog).getByRole('spinbutton', { name: 'Price (ILS)' }), '13');
    await user.click(within(dialog).getByRole('button', { name: 'Add price' }));
    await user.click(
      within(dialog).getByRole('button', { name: 'Remove the price of 02/03/2026' }),
    );
    await waitFor(() => {
      expect(sent).toHaveLength(2);
    });
    expect(sent[0]).toMatchObject({ method: 'PUT', body: { price: 13 } });
    expect(sent[1]).toEqual({
      method: 'DELETE',
      path: '/api/ledger/prices/XYZ.TA?day=2026-03-02',
      body: null,
    });
  });
});
