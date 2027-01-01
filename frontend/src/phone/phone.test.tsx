import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useLiveStore } from '../api/live.ts';
import type { LedgerAccount, LedgerHoldings, LedgerOverview } from '../api/ledger.ts';
import { holdingCell, holdingRows } from '../portfolio/holdingRows.tsx';
import { amountsHidden } from '../components/formatNumber.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useLivePrices } from '../components/useLivePrices.ts';
import { FakeEventSource } from '../test/fakeEventSource.ts';
import { renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { useHoldingsShow } from './holdingsShow.ts';
import { PhoneFrame } from './PhoneFrame.tsx';
import { PhoneHoldings } from './PhoneHoldings.tsx';
import { PhonePortfolio } from './PhonePortfolio.tsx';
import { startPhone } from './start.ts';

const hidden = () => useSettingsStore.getState().privacy.hide_amounts;
const hide = (hide_amounts: boolean) => {
  const { privacy, set } = useSettingsStore.getState();
  set({ privacy: { ...privacy, hide_amounts } });
};

const ACCOUNTS = [
  { id: 1, name: 'Bank', currency: 'ILS', kind: 'brokerage' },
  { id: 2, name: 'Abroad', currency: 'USD', kind: 'brokerage' },
] as unknown as LedgerAccount[];
const held = (symbol: string, account_id: number, units: number) => ({
  account_id,
  symbol,
  name: `${symbol} Inc.`,
  has_bars: symbol === 'NVDA',
  chart_symbol: symbol,
  model: false,
  currency: 'USD',
  units,
  cost: 1000,
  average_cost: 1000 / units,
  cost_ils: 3200,
  average_cost_ils: 3200 / units,
  lots: [{ day: '2026-01-05', units, cost: 1000, cost_ils: 3200 }],
});
const now = (symbol: string, account_id: number, value: number, gain: number) => ({
  account_id,
  symbol,
  price: 95,
  currency: 'USD',
  value,
  weight_pct: value / 100,
  day: { amount: 30, base: 2970, prices: 45, dollar: -15 },
  gain,
  gain_pct: gain / 32,
});
const HOLDINGS = {
  holdings: [held('AAPL', 1, 10), held('NVDA', 2, 20), held('LOST', 1, 5)],
  cash: [{ account_id: 1, currency: 'USD', amount: 50 }],
  balances: [],
  warnings: [],
} as unknown as LedgerHoldings;
const TOTAL = {
  value: 10_000,
  day: { amount: 60, base: 9940, prices: 90, dollar: -30 },
  closes_from: '2026-12-22',
  closes_to: '2026-12-23',
  still: [],
  start: '2026-01-05',
  profit: 1500,
  twr_pct: 12.345,
  gain: 629.67,
  gain_pct: 9.8,
  no_gain: [],
};
const OVERVIEW = {
  total: TOTAL,
  accounts: { '1': TOTAL, '2': TOTAL },
  holdings: [now('AAPL', 1, 3000, -170.33), now('NVDA', 2, 7000, 800)],
} as unknown as LedgerOverview;

beforeEach(() => {
  localStorage.setItem('chartlab.phone', '1');
  useUiStore.setState(useUiStore.getInitialState());
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useHoldingsShow.setState({ shows: 'day' });
  stubApi({
    '/api/inbox': { body: { messages: [], unread: 0, more: false } },
    '/api/ledger/accounts': { body: ACCOUNTS },
    '/api/ledger/holdings': { body: HOLDINGS },
    '/api/ledger/overview': { body: OVERVIEW },
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
  window.history.replaceState(null, '', '/');
});

describe('the phone (PH2)', () => {
  it('hides the amounts at each opening: at its start, and each time it is left', () => {
    hide(false);
    startPhone();
    expect(hidden()).toBe(true);
    expect(amountsHidden()).toBe(true);
    expect(window.location.hash).toBe('#/today');
    expect(document.head.querySelector('link[rel="manifest"]')).toHaveAttribute(
      'href',
      '/manifest.webmanifest',
    );
    hide(false); // the eye, in the app
    const visible = vi.spyOn(document, 'visibilityState', 'get');
    visible.mockReturnValue('hidden');
    document.dispatchEvent(new Event('visibilitychange'));
    expect(hidden()).toBe(true);
    visible.mockRestore();
    delete document.documentElement.dataset['phone'];
  });

  it('opens the page its address names', () => {
    window.history.replaceState(null, '', '/#/portfolio/net-worth');
    startPhone();
    expect(window.location.hash).toBe('#/portfolio/net-worth');
    delete document.documentElement.dataset['phone'];
  });

  it('asks for live prices only while its chart is on the screen', async () => {
    FakeEventSource.opened = [];
    vi.stubGlobal('EventSource', FakeEventSource);
    stubApi({
      '/api/symbols': { body: SYMBOLS.map((s) => ({ ...s, has_seconds: true })) },
      '/api/watchlists': { body: [] },
    });
    const Feed = () => {
      useLivePrices();
      return null;
    };
    renderWithQuery(<Feed />);
    await waitFor(() => {
      expect(FakeEventSource.opened).toHaveLength(1);
    });
    act(() => {
      useLiveStore.setState({
        prices: { AAPL: { symbol: 'AAPL', time: 1, price: 1, regular: true, day: '2026-12-31' } },
      });
      useUiStore.setState({ view: 'today' });
    });
    expect(FakeEventSource.opened[0]?.readyState).toBe(FakeEventSource.CLOSED);
    expect(FakeEventSource.opened).toHaveLength(1);
    // What it last said is no live price on the views after it.
    expect(useLiveStore.getState().prices).toEqual({});
  });

  it('goes between its views by the bar, and to the others by More', async () => {
    const user = userEvent.setup();
    act(() => {
      useUiStore.getState().setView('today');
    });
    renderWithQuery(<PhoneFrame />);
    const bar = screen.getByRole('navigation', { name: 'Views' });
    const names = within(bar)
      .getAllByRole('button')
      .map((b) => b.textContent);
    expect(names).toEqual(['Today', 'Portfolio', 'Chart', 'Markets', 'More']);
    const button = (name: string) => within(bar).getByRole('button', { name });
    expect(button('Today')).toHaveAttribute('aria-current', 'page');
    await user.click(button('Portfolio'));
    expect(useUiStore.getState().view).toBe('portfolio');
    expect(screen.getByRole('heading', { name: 'Portfolio' })).toBeInTheDocument();
    await user.click(button('More'));
    await user.click(
      within(screen.getByRole('dialog', { name: 'More' })).getByRole('button', { name: 'Status' }),
    );
    expect(useUiStore.getState().view).toBe('status');
    expect(button('More')).toHaveAttribute('aria-current', 'page');
    await user.click(button('More'));
    await user.click(screen.getByRole('button', { name: 'Alerts' }));
    expect(useUiStore.getState().view).toBe('alerts');
    await user.click(button('Chart'));
    // The chart's row: its symbol opens the search, its interval is a list.
    expect(screen.getByRole('button', { name: /^Symbol search/ })).toBeInTheDocument();
    fireEvent.change(screen.getByRole('combobox', { name: 'Interval' }), {
      target: { value: '1W' },
    });
    expect(screen.getByRole('combobox', { name: 'Interval' })).toHaveValue('1W');
  });

  it('shows each holding as the computer’s table does, the largest first', async () => {
    const user = userEvent.setup();
    renderWithQuery(
      <PhoneHoldings data={HOLDINGS} overview={OVERVIEW} accounts={ACCOUNTS} account={null} />,
    );
    const list = screen.getByRole('list', { name: 'Holdings' });
    const rows = within(list).getAllByRole('listitem');
    expect(rows.map((r) => /^(NVDA|AAPL|LOST|Total)/.exec(r.textContent)?.[1])).toEqual([
      'NVDA',
      'AAPL',
      'LOST', // no price
      'Total',
    ]);
    // Each number is the table's own cell.
    const nvda = holdingRows(HOLDINGS.holdings, OVERVIEW, null).find((r) => r.symbol === 'NVDA');
    if (nvda === undefined || rows[0] === undefined) throw new Error('no NVDA');
    const { container } = renderWithQuery(
      <>
        <p>{holdingCell(nvda, 'value')}</p>
        <p>{holdingCell(nvda, 'day')}</p>
        <p>
          {holdingCell(nvda, 'gain')} ({holdingCell(nvda, 'gain_pct')})
        </p>
      </>,
    );
    const [value, day, gain] = [...container.querySelectorAll('p')].map((p) => p.textContent);
    const summary = rows[0].querySelector('summary');
    expect(value).toBe('₪7,000.00');
    expect(summary).toHaveTextContent(`NVDAAbroad${value ?? ''}`);
    expect(summary?.textContent).toContain(day);
    await user.click(screen.getByRole('radio', { name: 'Since bought' }));
    expect(summary?.textContent).toContain(gain);
    expect(JSON.parse(localStorage.getItem('chartlab.phoneHoldings') ?? '{}')).toMatchObject({
      state: { shows: 'gain' },
    });
    // The rest of it, and its page when it has bars.
    await user.click(within(rows[0]).getByText('NVDA'));
    expect(within(rows[0]).getByText('Average cost')).toBeVisible();
    await user.click(within(rows[0]).getByRole('button', { name: 'Open NVDA’s page' }));
    expect(useUiStore.getState().view).toBe('symbol');
  });

  it('says no total while the prices are not known', () => {
    renderWithQuery(
      <PhoneHoldings data={HOLDINGS} overview={undefined} accounts={ACCOUNTS} account={null} />,
    );
    const rows = within(screen.getByRole('list', { name: 'Holdings' })).getAllByRole('listitem');
    expect(rows).toHaveLength(3);
    expect(screen.queryByText('Total')).not.toBeInTheDocument();
  });

  it('names the interval of a layout saved on seconds', () => {
    act(() => {
      useUiStore.getState().setView('chart');
      useChartStore.setState({ interval: '30s' });
    });
    renderWithQuery(<PhoneFrame />);
    expect(screen.getByRole('combobox', { name: 'Interval' })).toHaveDisplayValue('30 seconds');
    act(() => {
      useChartStore.setState({ interval: '1D' });
    });
  });

  it('shows one account’s holdings when it is chosen', () => {
    renderWithQuery(
      <PhoneHoldings data={HOLDINGS} overview={OVERVIEW} accounts={ACCOUNTS} account={2} />,
    );
    const rows = within(screen.getByRole('list', { name: 'Holdings' })).getAllByRole('listitem');
    expect(rows).toHaveLength(2);
    expect(rows[1]).toHaveTextContent('₪7,000.00');
    expect(screen.queryByText('Cash and balances')).not.toBeInTheDocument();
  });

  it('has four tabs of the portfolio, and the other five in a list', async () => {
    const user = userEvent.setup();
    act(() => {
      useUiStore.getState().openPage('portfolio', 'holdings');
    });
    renderWithQuery(<PhonePortfolio className={undefined} />);
    const tabs = await screen.findByRole('tablist', { name: 'Portfolio views' });
    expect(
      within(tabs)
        .getAllByRole('tab')
        .map((t) => t.textContent),
    ).toEqual(['Holdings', 'Performance', 'Net worth', 'Income']);
    expect(await screen.findByRole('list', { name: 'Holdings' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'More of the portfolio' }));
    const list = screen.getByRole('dialog', { name: 'More of the portfolio' });
    const others = within(list).getAllByRole('listitem');
    expect(others.map((o) => o.textContent)).toEqual([
      'Decisions',
      'Allocation',
      'Risk',
      'Stress',
      'Goals',
    ]);
    await user.click(within(list).getByRole('button', { name: 'Goals' }));
    expect(screen.getByRole('heading', { name: 'Goals', level: 2 })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'More of the portfolio' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
  });
});
