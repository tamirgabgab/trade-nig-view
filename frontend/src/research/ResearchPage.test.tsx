import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';

import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery as render, stubApi } from '../test/render.tsx';
import { points, signedPercent, trendText, yearsBack } from './format.ts';
import { ResearchPage } from './ResearchPage.tsx';

const PERIODS = ['1W', '1M', '3M', 'YTD', '1Y', '3Y'];
const returns = (base: number) => Object.fromEntries(PERIODS.map((p, i) => [p, base * (i + 1)]));

const row = (symbol: string, base: number, over: object = {}) => ({
  symbol,
  display: symbol,
  name: `${symbol} Inc.`,
  last: '2026-11-20',
  returns: returns(base),
  relative: returns(base / 2),
  trend: 0.031,
  direction: 'up',
  ...over,
});

const SECTORS = {
  basis: 'total',
  periods: PERIODS,
  window: 63,
  market: row('SPY', 0.01, { relative: null, trend: null, direction: null }),
  groups: [
    {
      name: 'Information Technology',
      benchmark: row('XLK', 0.02),
      members: [
        row('AAPL', -0.01, { trend: -0.05, direction: 'down' }),
        row('NEW', 0.03, {
          returns: { ...returns(0.03), '3Y': null },
          relative: { ...returns(0.01), '3Y': null },
          trend: null,
          direction: null,
        }),
      ],
      price_only: false,
    },
    {
      name: 'Tel Aviv 35',
      benchmark: row('TA35', 0.015, { relative: null, trend: null, direction: null }),
      members: [row('TEVA.TA', 0.02)],
      price_only: true,
    },
  ],
  missing: [],
  failed: [],
};

const STRENGTH = {
  symbol: 'XLK',
  benchmark: 'SPY',
  basis: 'total',
  window: 63,
  in_dollars: false,
  time: ['2025-11-20', '2025-11-21', '2026-11-20'],
  rs: [100, 101.5, 112.4],
  trend: [null, null, 0.031],
  direction: 'up',
};

function stub(strength: (url: URL) => object = () => STRENGTH, sectors: object = SECTORS) {
  const asked: URL[] = [];
  stubApi({
    '/api/sectors/returns': (url) => {
      asked.push(url);
      return jsonResponse({ ...sectors, basis: url.searchParams.get('basis') });
    },
    '/api/sectors/strength': (url) => {
      asked.push(url);
      return jsonResponse(strength(url));
    },
  });
  return asked;
}

beforeEach(() => {
  useChartStore.setState({ ...useChartStore.getInitialState(), symbol: 'MSFT' });
  useUiStore.setState({ view: 'research', pageTabs: {} });
});

describe('format', () => {
  it('writes returns, points and trends', () => {
    expect(signedPercent(0.1234)).toBe('+12.34%');
    expect(signedPercent(-0.05)).toBe('−5.00%');
    expect(signedPercent(-0.0001)).toBe('−0.01%');
    expect(signedPercent(-0.00001)).toBe('0.00%'); // not "−0.00%"
    expect(signedPercent(null)).toBe('—');
    expect(points(0.021)).toBe('+2.10');
    expect(trendText(0.031, 'up')).toBe('↑ +3.10%');
    expect(trendText(-0.05, 'down')).toBe('↓ −5.00%');
    expect(trendText(null, null)).toBe('—');
    expect(yearsBack('2026-11-20', 3)).toBe('2023-11-20');
    expect(yearsBack('2024-02-29', 1)).toBe('2023-03-01');
  });
});

describe('ResearchPage', () => {
  it('shows each sector by its ETF, against the market, and its members when opened', async () => {
    const user = userEvent.setup();
    stub();
    render(<ResearchPage className={undefined} />);

    const table = await screen.findByRole('table', { name: 'Returns by sector' });
    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((h) => h.textContent),
    ).toEqual(['Sector', ...PERIODS, 'RS trend (63)']);
    const market = within(table).getByRole('row', { name: /SPY the market/ });
    expect(within(market).getAllByRole('cell')[0]).toHaveTextContent('+1.00%');
    const tech = within(table).getByRole('row', { name: /Information Technology/ });
    // The ETF's return, and under it the difference from the market in points.
    const week = within(tech).getAllByRole('cell')[0];
    expect(week).toHaveTextContent('+2.00%+1.00');
    expect(week).toHaveAttribute(
      'title',
      'XLK 1W: +2.00% (total return); +1.00 points against SPY',
    );
    // The colour says the sign; the text keeps the text colour (no colour alone).
    expect(week?.style.background).toContain('--color-gain-fill');
    expect(
      within(tech).getByRole('button', { name: /^Relative strength of XLK against SPY/ }),
    ).toHaveTextContent('↑ +3.10%');

    // Members only once the sector is opened.
    expect(within(table).queryByRole('row', { name: /AAPL/ })).not.toBeInTheDocument();
    await user.click(within(tech).getByRole('button', { name: /Information Technology/ }));
    const aapl = within(table).getByRole('row', { name: /AAPL/ });
    const cell = within(aapl).getAllByRole('cell')[0];
    expect(cell).toHaveTextContent('−1.00%−0.50');
    expect(cell?.style.background).toContain('--color-loss-fill');
    expect(
      within(aapl).getByRole('button', { name: /Relative strength of AAPL/ }),
    ).toHaveTextContent('↓ −5.00%');
    // A history that does not reach a period is an empty cell, said in words.
    const young = within(table).getByRole('row', { name: /NEW/ });
    const threeYears = within(young).getAllByRole('cell')[5];
    expect(threeYears).toHaveTextContent('—');
    expect(threeYears).toHaveAttribute('title', 'NEW 3Y: its history does not reach back that far');
  });

  it("opens on a sector from Markets: Returns, the sector's row open and focused (UX6)", async () => {
    stub();
    Element.prototype.scrollIntoView = vi.fn();
    render(<ResearchPage className={undefined} />);
    await userEvent.setup().click(await screen.findByRole('tab', { name: 'Correlation' }));
    act(() => {
      useUiStore.getState().openSector('Information Technology');
    });
    expect(screen.getByRole('tab', { name: 'Returns' })).toHaveAttribute('aria-selected', 'true');
    const open = await screen.findByRole('button', { name: /Information Technology/ });
    await waitFor(() => {
      expect(open).toHaveFocus();
    });
    expect(open).toHaveAttribute('aria-expanded', 'true');
    expect(useUiStore.getState().sectorFocus).toBeNull();
  });

  it('names the groups of tabs, which stay thirteen tabs (FL1)', async () => {
    stub();
    render(<ResearchPage className={undefined} />);
    expect(await screen.findAllByRole('tab')).toHaveLength(13);
    const before = (tab: string) => screen.getByRole('tab', { name: tab }).previousElementSibling;
    expect(before('Residuals')).toHaveTextContent('Quant');
    expect(before('Events')).toHaveTextContent('Studies');
    expect(before('Events')).toHaveAttribute('aria-hidden', 'true');
  });

  it('says that Tel Aviv is set against its index by price', async () => {
    const user = userEvent.setup();
    stub();
    render(<ResearchPage className={undefined} />);
    const group = await screen.findByRole('button', { name: /Tel Aviv 35/ });
    // The index is in shekels: it has no line against the market.
    const index = screen.getByRole('row', { name: /Tel Aviv 35/ });
    expect(within(index).queryByRole('button', { name: /Relative strength/ })).toBeNull();
    await user.click(group);
    expect(
      screen.getByText('Against TA35 both sides are price returns: an index pays no dividends.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /TEVA\.TA/ }).querySelector('td')).toHaveAttribute(
      'title',
      'TEVA.TA 1W: +2.00% (total return); +1.00 points against TA35 (price return on both sides)',
    );
  });

  it('switches between total and price returns', async () => {
    const user = userEvent.setup();
    const asked = stub();
    render(<ResearchPage className={undefined} />);
    await screen.findByRole('table', { name: 'Returns by sector' });
    expect(screen.getByText(/Total returns \(dividends reinvested\)/)).toBeInTheDocument();
    await user.click(screen.getByRole('radio', { name: 'Price return' }));
    expect(await screen.findByText(/^Price returns by calendar date/)).toBeInTheDocument();
    expect(asked.map((u) => u.searchParams.get('basis'))).toEqual(['total', 'price']);
  });

  it('charts a symbol on a click of its name', async () => {
    const user = userEvent.setup();
    stub();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('button', { name: 'XLK' }));
    expect(useChartStore.getState().symbol).toBe('XLK');
    expect(useUiStore.getState().view).toBe('chart');
  });

  it('names the symbols still downloading', async () => {
    stub(undefined, { ...SECTORS, missing: ['JPM', 'XLF'] });
    render(<ResearchPage className={undefined} />);
    expect(await screen.findByText(/Still downloading: JPM, XLF\./)).toHaveAttribute(
      'role',
      'status',
    );
  });

  it('tells a failed download and a row without bars from a short history', async () => {
    const user = userEvent.setup();
    const none = Object.fromEntries(PERIODS.map((p) => [p, null]));
    const empty = { last: null, returns: none, relative: null, trend: null, direction: null };
    stub(undefined, {
      ...SECTORS,
      failed: ['GONE'],
      groups: [
        {
          name: 'Financials',
          benchmark: row('XLF', 0.01, empty),
          members: [row('GONE', 0, empty), row('JPM', 0.02, { trend: null, direction: null })],
          price_only: false,
        },
      ],
    });
    render(<ResearchPage className={undefined} />);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No daily bars could be loaded for GONE',
    );
    await user.click(screen.getByRole('button', { name: /Financials/ }));
    const gone = screen.getByRole('row', { name: /GONE/ });
    expect(within(gone).getAllByRole('cell')[0]).toHaveAttribute(
      'title',
      'GONE: its daily bars are not here yet',
    );
    // JPM has years of bars: its trend is empty because its reference has none yet.
    expect(
      within(screen.getByRole('row', { name: /JPM/ })).getByRole('button', {
        name: /Relative strength of JPM/,
      }),
    ).toHaveAttribute('title', 'XLF: its daily bars are not here yet');
  });

  it('opens the relative strength of the row whose trend is clicked', async () => {
    const user = userEvent.setup();
    const asked = stub((url) => ({
      ...STRENGTH,
      symbol: url.searchParams.get('symbol'),
      benchmark: url.searchParams.get('benchmark') ?? 'XLK',
      window: Number(url.searchParams.get('window')),
    }));
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('button', { name: /Information Technology/ }));
    await user.click(screen.getByRole('button', { name: /Relative strength of AAPL/ }));

    expect(screen.getByRole('tab', { name: 'Relative strength' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(await screen.findByRole('status')).toHaveTextContent(
      'AAPL against XLK: over the last 63 sessions its fitted line is rising.',
    );
    // The numbers once, in the readout.
    expect(
      screen.getByText(/20\/11\/2026 · 112\.40 \(\+12\.40% since 20\/11\/2025\) · trend \+3\.10%/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('img', {
        name: 'AAPL against XLK, 100 on 20/11/2025: 112.40 on 20/11/2026',
      }),
    ).toBeInTheDocument();
    const strength = () => asked.filter((u) => u.pathname.endsWith('/strength')).at(-1);
    // Its own reference, one year back from the market's last bar, 63 sessions.
    expect(Object.fromEntries(strength()?.searchParams ?? [])).toEqual({
      symbol: 'AAPL',
      basis: 'total',
      window: '63',
      since: '2025-11-20',
    });

    // Another benchmark, the whole history and a shorter window.
    await user.selectOptions(screen.getByRole('combobox', { name: 'Against' }), 'SPY');
    await user.click(screen.getByRole('radio', { name: 'All' }));
    await user.selectOptions(screen.getByRole('combobox', { name: 'Trend over' }), '21');
    expect(await screen.findByText(/AAPL against SPY: /)).toBeInTheDocument();
    expect(Object.fromEntries(strength()?.searchParams ?? [])).toEqual({
      symbol: 'AAPL',
      basis: 'total',
      window: '21',
      benchmark: 'SPY',
    });
    // Another symbol goes back to its own reference.
    await user.selectOptions(screen.getByRole('combobox', { name: 'Symbol' }), 'TEVA.TA');
    expect(strength()?.searchParams.get('benchmark')).toBeNull();
    expect(strength()?.searchParams.get('symbol')).toBe('TEVA.TA');
  });

  it('says when a line was converted to dollars or compared by price', async () => {
    const user = userEvent.setup();
    stub(() => ({ ...STRENGTH, symbol: 'TEVA.TA', in_dollars: true, basis: 'price' }));
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Relative strength' }));
    const status = await screen.findByRole('status');
    expect(status).toHaveTextContent('Both are in US dollars');
    expect(status).toHaveTextContent('Price returns on both sides: an index pays no dividends.');
  });

  it('names the basis the server used, and shows a failed list of sectors', async () => {
    const user = userEvent.setup();
    stub(() => ({ ...STRENGTH, basis: 'price' }));
    const { unmount } = render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Relative strength' }));
    // Total returns were asked; an index made it a price comparison, and the note says price.
    expect(await screen.findByText(/The ratio of the two price series/)).toBeInTheDocument();
    unmount();

    stubApi({
      '/api/sectors/returns': { status: 500, body: { title: 'x', status: 500, detail: 'boom' } },
    });
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Relative strength' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('boom');
  });

  it('shows why a strength cannot be drawn', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/sectors/returns': { body: SECTORS },
      '/api/sectors/strength': {
        status: 503,
        body: { title: 'x', status: 503, detail: 'The daily bars of XLK are not here yet' },
      },
    });
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Relative strength' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('are not here yet');
  });
});

describe('the Map tab (G4)', () => {
  it('lays every member out as one tile per sector, coloured by its return, and charts a tile', async () => {
    const user = userEvent.setup();
    stub();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Map' }));
    const map = await screen.findByRole('group', {
      name: "The sectors' members by their 1M total return",
    });
    const tech = within(map).getByRole('group', { name: 'Information Technology' });
    // Its ETF in the title, its members as tiles: a loss in the down colour, a gain in the up.
    expect(tech).toHaveTextContent('XLK +4.00%');
    const aapl = within(tech).getByRole('button', {
      name: 'AAPL −2.00%: AAPL Inc., 1M. Chart it',
    });
    expect(aapl.style.background).toContain('--color-loss-fill');
    const fresh = within(tech).getByRole('button', { name: /^NEW \+6.00%: NEW Inc., 1M/ });
    expect(fresh.style.background).toContain('--color-gain-fill');
    expect(within(map).getByRole('group', { name: 'Tel Aviv 35' })).toBeInTheDocument();
    // The members are 2026's leaders: the warning is always there.
    expect(screen.getByText(/Survivorship:/)).toBeInTheDocument();

    // A period with no history for a tile: a plain tile that says so.
    await user.selectOptions(screen.getByRole('combobox', { name: 'Period' }), '3Y');
    const plain = within(map).getByRole('button', { name: /^NEW: NEW Inc., no history back 3Y/ });
    expect(plain.style.background).toBe('');

    await user.click(within(map).getByRole('button', { name: /^AAPL/ }));
    expect(useChartStore.getState().symbol).toBe('AAPL');
    expect(useUiStore.getState().view).toBe('chart');
  });
});
