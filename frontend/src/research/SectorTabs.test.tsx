import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import {
  act,
  fireEvent,
  render as renderPlain,
  screen,
  waitFor,
  within,
} from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { WATCHLISTS_KEY } from '../api/watchlists.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery as render, stubApi } from '../test/render.tsx';
import { ResearchPage } from './ResearchPage.tsx';

// The Correlation, Rotation and Breadth tabs (E3, ADR 0068), on stubbed answers.

const SECTORS = {
  basis: 'total',
  periods: [],
  window: 63,
  market: {
    symbol: 'SPY',
    display: 'SPY',
    name: 'SPY',
    last: '2026-11-20',
    returns: {},
    relative: null,
    trend: null,
    direction: null,
  },
  groups: [
    { name: 'Information Technology', benchmark: null, members: [], price_only: false },
    { name: 'Tel Aviv 35', benchmark: null, members: [], price_only: true },
  ],
  missing: [],
  failed: [],
};

const named = (symbol: string) => ({ symbol, display: symbol });

const correlation = (url: URL) => {
  const group = url.searchParams.get('group');
  const symbols = (group === null ? ['SPY', 'XLK', 'XLF'] : ['XLK', 'AAPL']).map(named);
  if (url.searchParams.get('tel_aviv') === 'true') symbols.push(named('TA35'));
  const a = url.searchParams.get('a');
  const b = url.searchParams.get('b');
  return {
    group,
    window: Number(url.searchParams.get('window')),
    basis: url.searchParams.get('basis'),
    symbols,
    days: 1200,
    as_of: '2026-11-20',
    matrix: symbols.map((_, i) =>
      symbols.map((__, j) => (i === j ? 1 : i + j === 1 ? 0.83 : -0.4)),
    ),
    asynchronous: symbols.length === 4,
    survivorship: group !== null,
    pair:
      a === null || b === null
        ? null
        : { a, b, time: ['2026-11-18', '2026-11-19', '2026-11-20'], rho: [null, 0.5, 0.83] },
    missing: [],
    failed: [],
  };
};

const rotation = (url: URL) => {
  const group = url.searchParams.get('group');
  const head = (x: number, y: number) => [
    { time: '2026-11-13', x: x - 1, y: y - 1 },
    { time: '2026-11-20', x, y },
  ];
  return {
    group,
    benchmark: named(group === null ? 'SPY' : 'XLK'),
    basis: url.searchParams.get('basis'),
    strength: Number(url.searchParams.get('strength')),
    momentum: Number(url.searchParams.get('momentum')),
    step: 5,
    trail: 8,
    points: [
      {
        ...named(group === null ? 'XLK' : 'AAPL'),
        x: 103.2,
        y: 101.4,
        quadrant: 'leading',
        trail: head(103.2, 101.4),
      },
      {
        ...named(group === null ? 'XLF' : 'NVDA'),
        x: 97.5,
        y: 100.6,
        quadrant: 'improving',
        trail: head(97.5, 100.6),
      },
      { ...named('NEW'), x: null, y: null, quadrant: null, trail: [] },
    ],
    normalized: url.searchParams.get('normalized') === 'true',
    converted: url.searchParams.has('watchlist') ? ['TEVA'] : [],
    survivorship: group !== null,
    missing: [],
    failed: [],
  };
};

const breadth = (url: URL) => ({
  group: url.searchParams.get('group'),
  members: url.searchParams.get('group') === null ? 55 : 5,
  counted50: 5,
  counted200: 4,
  time: ['2026-11-18', '2026-11-19', '2026-11-20'],
  above50: [40, 60, 60],
  above200: [null, 75, 50],
  advance_decline: [0, 3, 1],
  missing: [],
  failed: [],
});

function stub() {
  const asked: URL[] = [];
  const route = (answer: (url: URL) => object) => (url: URL) => {
    asked.push(url);
    return jsonResponse(answer(url));
  };
  stubApi({
    '/api/sectors/returns': { body: SECTORS },
    '/api/sectors/correlation': route(correlation),
    '/api/sectors/rotation': route(rotation),
    '/api/sectors/breadth': route(breadth),
  });
  return (path: string) => asked.filter((u) => u.pathname.endsWith(path)).at(-1)?.searchParams;
}

async function open(tab: string) {
  const user = userEvent.setup();
  render(<ResearchPage className={undefined} />);
  await user.click(await screen.findByRole('tab', { name: tab }));
  return user;
}

beforeEach(() => {
  useUiStore.setState({ view: 'research' });
});

describe('the Correlation tab', () => {
  it('shows the matrix of the sector ETFs with a number in every cell', async () => {
    const last = stub();
    await open('Correlation');
    const table = await screen.findByRole('table', { name: 'Correlation of daily returns' });
    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((h) => h.textContent),
    ).toEqual(['SPY', 'XLK', 'XLF']);
    const row = within(table).getAllByRole('row')[1] as HTMLElement; // SPY's, under the header
    // The diagonal is 1 and not a button; a pair is a button named by both and its value.
    expect(
      within(row)
        .getAllByRole('cell')
        .map((c) => c.textContent),
    ).toEqual(['1.00', '0.83', '−0.40']);
    const cell = within(row).getByRole('button', { name: 'SPY and XLK: 0.83' });
    // Together is blue and apart orange around a neutral zero (UX4: not gain/loss colours); the
    // number carries the value.
    expect(cell.closest('td')?.style.background).toContain('--color-corr-pos');
    expect(
      within(row).getByRole('button', { name: 'SPY and XLF: −0.40' }).closest('td')?.style
        .background,
    ).toContain('--color-corr-neg');
    expect(
      screen.getByText(/over the last 63 of the 1200 sessions every symbol has/),
    ).toBeVisible();
    expect(Object.fromEntries(last('/correlation') ?? [])).toEqual({
      window: '63',
      basis: 'total',
    });
    // The sector ETFs carry no survivorship warning.
    expect(screen.queryByText(/Survivorship/)).not.toBeInTheDocument();
  });

  it('opens a pair over time, and warns for members and for mixed markets', async () => {
    const last = stub();
    const user = await open('Correlation');
    await user.click(await screen.findByRole('button', { name: 'SPY and XLK: 0.83' }));
    expect(
      await screen.findByRole('img', {
        name: 'The correlation of SPY and XLK over 63 sessions, from 18/11/2026 to 20/11/2026: 0.83 at the end',
      }),
    ).toBeInTheDocument();
    expect(last('/correlation')?.get('a')).toBe('SPY');
    expect(screen.getByRole('button', { name: 'SPY and XLK: 0.83' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );

    await user.click(screen.getByRole('checkbox', { name: /Add the other markets/ }));
    expect(await screen.findByText(/Different closing times/)).toBeInTheDocument();
    expect(last('/correlation')?.get('tel_aviv')).toBe('true');

    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Set' }),
      'Information Technology',
    );
    expect(await screen.findByText(/Survivorship:/)).toBeInTheDocument();
    expect(last('/correlation')?.get('group')).toBe('Information Technology');
    // A group is one market: no index to add, and the pair of the last set is gone.
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument();
    expect(last('/correlation')?.get('a')).toBeNull();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Window' }), '252');
    expect(last('/correlation')?.get('window')).toBe('252');
  });
});

describe('two lines that end together', () => {
  it('keeps their names apart', async () => {
    stubApi({
      '/api/sectors/returns': { body: SECTORS },
      '/api/sectors/breadth': {
        body: {
          ...breadth(new URL('http://x/')),
          above50: [40, 100, 100],
          above200: [null, 100, 100],
        },
      },
    });
    await open('Breadth');
    const shares = await screen.findByRole('img', { name: /^Percent of members above/ });
    const at = (name: string) => Number(within(shares).getByText(name).getAttribute('y'));
    // Both end at 100%: the names are the lines' identity, so they must not print on each other.
    expect(Math.abs(at('50d') - at('200d'))).toBeGreaterThanOrEqual(14);
  });
});

describe('a set with too few shared days, or with an index', () => {
  it('says why the matrix is empty and when returns are by price', async () => {
    stubApi({
      '/api/sectors/returns': { body: SECTORS },
      '/api/sectors/correlation': {
        body: {
          ...correlation(new URL('http://x/?window=63&basis=total')),
          basis: 'price',
          days: 40,
          matrix: [
            [null, null, null],
            [null, null, null],
            [null, null, null],
          ],
        },
      },
    });
    await open('Correlation');
    expect(
      await screen.findByText(
        /share only 40 sessions \(to 20\/11\/2026\); a window of 63 needs 64\. Choose a shorter window\./,
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Price returns for every series: the set holds an index/),
    ).toBeVisible();
  });
});

describe('the Rotation tab', () => {
  it('draws every sector with its name and lists the same numbers in a table', async () => {
    const last = stub();
    const user = await open('Rotation');
    const map = await screen.findByRole('img', {
      name: 'Rotation against SPY: XLK leading, XLF improving',
    });
    // Each symbol is named on the map (never told by colour), with the four quadrants.
    for (const text of ['XLK', 'XLF', 'Leading', 'Weakening', 'Lagging', 'Improving']) {
      expect(within(map).getByText(text)).toBeInTheDocument();
    }
    const table = screen.getByRole('table', { name: 'Rotation by symbol' });
    expect(within(table).getByRole('row', { name: /^XLK/ })).toHaveTextContent(
      'XLK103.20101.40Leading',
    );
    // A symbol without enough bars has no point, and the table says why.
    expect(within(map).queryByText('NEW')).not.toBeInTheDocument();
    expect(within(table).getByRole('row', { name: /^NEW/ })).toHaveTextContent('not enough bars');
    expect(screen.getByText(/ChartLab’s own formula|ChartLab's own formula/)).toBeInTheDocument();
    // The trail's length is the answer's own, whatever the first symbol's trail holds.
    expect(
      screen.getByText(/A trail is the last 8 positions, 5 sessions apart/),
    ).toBeInTheDocument();
    expect(Object.fromEntries(last('/rotation') ?? [])).toEqual({
      strength: '63',
      momentum: '21',
      basis: 'total',
    });
    expect(screen.queryByText(/Survivorship/)).not.toBeInTheDocument();

    await user.selectOptions(screen.getByRole('combobox', { name: 'Strength over' }), '126');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Momentum over' }), '10');
    expect(await screen.findByText(/its own average of 126 sessions/)).toBeInTheDocument();
    expect(last('/rotation')?.get('momentum')).toBe('10');
  });

  it("maps a watchlist against SPY, in each symbol's own moves on request (LK5)", async () => {
    const asked: URLSearchParams[] = [];
    const lists = [
      { name: 'Mine', revision: 3, updated_at: '', sections: [{ title: 'A', symbols: ['XLK'] }] },
    ];
    stubApi({
      '/api/watchlists': { body: { watchlists: lists } },
      '/api/sectors/returns': { body: SECTORS },
      '/api/sectors/rotation': (url: URL) => {
        asked.push(url.searchParams);
        return jsonResponse(rotation(url));
      },
    });
    const user = await open('Rotation');
    const set = screen.getByRole('combobox', { name: 'Set' });
    await within(set).findByRole('option', { name: 'Mine' });
    await user.selectOptions(set, 'Mine');
    // The list by its name, not as a group; no warning about today's leaders; the currency said.
    expect(await screen.findByText(/TEVA: taken to dollars/)).toBeInTheDocument();
    expect(asked.at(-1)?.get('watchlist')).toBe('Mine');
    expect(asked.at(-1)?.has('group')).toBe(false);
    expect(screen.queryByText(/Survivorship/)).not.toBeInTheDocument();
    expect(screen.queryByText(/typical one-day moves/)).not.toBeInTheDocument();

    await user.click(screen.getByRole('checkbox', { name: "In each symbol's own moves" }));
    expect(await screen.findByText(/typical one-day moves/)).toBeInTheDocument();
    expect(asked.at(-1)?.get('normalized')).toBe('true');
  });

  it('goes back to the sector ETFs when the chosen watchlist is gone, and dates a stopped symbol', async () => {
    const asked: URLSearchParams[] = [];
    let lists = [
      { name: 'Mine', revision: 1, updated_at: '', sections: [{ title: 'A', symbols: ['XLK'] }] },
    ];
    stubApi({
      '/api/watchlists': () => jsonResponse({ watchlists: lists }),
      '/api/sectors/returns': { body: SECTORS },
      '/api/sectors/rotation': (url: URL) => {
        asked.push(url.searchParams);
        const body = rotation(url);
        const gone = { ...named('OLD'), x: null, y: null, quadrant: null, trail: [] };
        return jsonResponse({
          ...body,
          points: [...body.points, { ...gone, stopped: '2026-09-11' }],
        });
      },
    });
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const user = userEvent.setup();
    renderPlain(
      <QueryClientProvider client={queryClient}>
        <ResearchPage className={undefined} />
      </QueryClientProvider>,
    );
    await user.click(await screen.findByRole('tab', { name: 'Rotation' }));
    const set = screen.getByRole('combobox', { name: 'Set' });
    await within(set).findByRole('option', { name: 'Mine' });
    await user.selectOptions(set, 'Mine');
    expect(await screen.findByText('no bars since 11/09/2026')).toBeInTheDocument();
    await waitFor(() => {
      expect(asked.at(-1)?.get('watchlist')).toBe('Mine');
    });

    // Edited elsewhere under the same name and revision: the map is asked for again.
    const before = asked.length;
    lists = lists.map((w) => ({ ...w, sections: [{ title: 'A', symbols: ['XLK', 'XLF'] }] }));
    await act(() => queryClient.invalidateQueries({ queryKey: WATCHLISTS_KEY }));
    await waitFor(() => {
      expect(asked.length).toBeGreaterThan(before);
    });

    lists = [];
    await act(() => queryClient.invalidateQueries({ queryKey: WATCHLISTS_KEY }));
    await waitFor(() => {
      expect(set).toHaveValue('');
    });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(asked.some((q) => q.has('group'))).toBe(false);
  });

  it('shows the trail of the followed symbol alone on a crowded map (LK5)', async () => {
    const many = Array.from({ length: 26 }, (_, k) => ({
      ...named(`S${String(k)}`),
      x: 101,
      y: 102,
      quadrant: 'leading',
      trail: [
        { time: '2026-11-13', x: 100.5, y: 101 },
        { time: '2026-11-20', x: 101, y: 102 },
      ],
    }));
    stubApi({
      '/api/sectors/returns': { body: SECTORS },
      '/api/sectors/rotation': (url: URL) => jsonResponse({ ...rotation(url), points: many }),
    });
    const user = await open('Rotation');
    const map = await screen.findByRole('img', { name: /^Rotation against SPY/ });
    const line = (symbol: string) =>
      map.querySelector<SVGLineElement>(`[data-symbol="${symbol}"] line`)?.style.opacity;
    expect(line('S3')).toBe('0');
    await user.click(screen.getByRole('button', { name: 'S3' }));
    expect([line('S3'), line('S4')]).toEqual(['', '0']);
    expect(screen.getByText(/with more than 25 symbols/)).toBeInTheDocument();
  });

  it('replays the trail from its first day, stops at the last, and follows a symbol (G4)', async () => {
    stub();
    const user = await open('Rotation');
    await screen.findByRole('img', { name: 'Rotation against SPY: XLK leading, XLF improving' });
    const table = screen.getByRole('table', { name: 'Rotation by symbol' });
    const slider = screen.getByRole('slider', { name: 'Day of the trail' });
    expect(slider).toHaveAttribute('aria-valuetext', '20/11/2026');

    // A day back: the map, its name and the table all read that day.
    fireEvent.change(slider, { target: { value: '0' } });
    expect(
      screen.getByRole('img', {
        name: 'Rotation against SPY on 13/11/2026: XLK leading, XLF lagging',
      }),
    ).toBeInTheDocument();
    expect(within(table).getByRole('row', { name: /^XLF/ })).toHaveTextContent(
      'XLF96.5099.60Lagging',
    );
    // A symbol with no trail reads the same on any day.
    expect(within(table).getByRole('row', { name: /^NEW/ })).toHaveTextContent('not enough bars');

    // Play runs on to the last day and stops there: it never loops.
    await user.click(screen.getByRole('button', { name: 'Play' }));
    expect(screen.getByRole('button', { name: 'Pause' })).toBeInTheDocument();
    await waitFor(
      () => {
        expect(screen.getByRole('button', { name: 'Play' })).toBeInTheDocument();
      },
      { timeout: 3000 },
    );
    expect(slider).toHaveAttribute('aria-valuetext', '20/11/2026');
    expect(within(table).getByRole('row', { name: /^XLF/ })).toHaveTextContent('Improving');
    // It comes to rest: the map reads the last bar again, as before a play.
    expect(
      screen.getByRole('img', { name: 'Rotation against SPY: XLK leading, XLF improving' }),
    ).toBeInTheDocument();

    // A name in the table follows that symbol; a second click lets it go.
    const follow = within(table).getByRole('button', { name: /XLK/ });
    await user.click(follow);
    expect(follow).toHaveAttribute('aria-pressed', 'true');
    await user.click(follow);
    expect(follow).toHaveAttribute('aria-pressed', 'false');
  });

  it('draws each sector ETF in its sector colour, beside its name in the table too (G0)', async () => {
    const etf = (symbol: string, sector: string) => ({
      symbol,
      display: symbol,
      name: symbol,
      type: 'etf',
      group: sector,
      exchange: 'NYSE Arca',
      sector,
    });
    stubApi({
      '/api/symbols': {
        body: [etf('XLK', 'Information Technology'), etf('XLF', 'Financials')],
      },
      '/api/sectors/returns': { body: SECTORS },
      '/api/sectors/rotation': (url: URL) => jsonResponse(rotation(url)),
    });
    await open('Rotation');
    const map = await screen.findByRole('img', { name: /^Rotation against SPY/ });
    await waitFor(() => {
      expect(within(map).getByText('XLK').closest('g[data-symbol]')).toHaveAttribute(
        'style',
        'color: var(--color-sector-1);',
      );
    });
    expect(within(map).getByText('XLF').closest('g[data-symbol]')).toHaveAttribute(
      'style',
      'color: var(--color-sector-4);',
    );
    const table = screen.getByRole('table', { name: 'Rotation by symbol' });
    const dot = within(table).getByRole('row', { name: /^XLK/ }).querySelector('[aria-hidden]');
    expect(dot).toHaveAttribute('style', 'background: var(--color-sector-1);');
  });

  it('warns for members and goes back to the ETFs from the warning', async () => {
    const last = stub();
    const user = await open('Rotation');
    await user.selectOptions(
      await screen.findByRole('combobox', { name: 'Set' }),
      'Information Technology',
    );
    expect(
      await screen.findByRole('img', {
        name: 'Rotation against XLK: AAPL leading, NVDA improving',
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole('note')).toHaveTextContent(
      'these members are the leading stocks of 2026',
    );
    await user.click(screen.getByRole('button', { name: 'see the sectors by their ETFs' }));
    expect(await screen.findByRole('img', { name: /^Rotation against SPY/ })).toBeInTheDocument();
    expect(last('/rotation')?.get('group')).toBeNull();
    expect(screen.getByRole('combobox', { name: 'Set' })).toHaveValue('');
  });
});

describe('the Breadth tab', () => {
  it('always carries the survivorship warning and shows both shares and the line', async () => {
    const last = stub();
    const user = await open('Breadth');
    expect(await screen.findByRole('note')).toHaveTextContent('Survivorship:');
    expect(
      await screen.findByText(
        '55 members on 20/11/2026: 60.00% above their 50-day average (of 5 that have one) and 50.00% above their 200-day average (of 4).',
      ),
    ).toBeInTheDocument();
    const shares = screen.getByRole('img', { name: /^Percent of members above/ });
    // Two lines, each named at its end.
    expect(within(shares).getByText('50d')).toBeInTheDocument();
    expect(within(shares).getByText('200d')).toBeInTheDocument();
    expect(
      screen.getByRole('img', { name: 'Advance/decline line from 18/11/2026: 1 on 20/11/2026' }),
    ).toBeInTheDocument();
    // Breadth reads closes: no total or price switch here.
    expect(screen.queryByRole('radio', { name: 'Total return' })).not.toBeInTheDocument();
    // The range is a number of years: the backend counts back from the group's own last day,
    // so it works before the market's date is known.
    expect(last('/breadth')?.get('years')).toBe('1');
    await user.click(screen.getByRole('radio', { name: '3Y' }));
    await screen.findByRole('radio', { name: '3Y', checked: true });
    expect(last('/breadth')?.get('years')).toBe('3');

    await user.selectOptions(screen.getByRole('combobox', { name: 'Members of' }), 'Tel Aviv 35');
    expect(
      await screen.findByText(/With 5 members a share moves in steps of 20.00 points/),
    ).toBeVisible();
    expect(last('/breadth')?.get('group')).toBe('Tel Aviv 35');
    // The warning's way out: the sector ETFs on the rotation map.
    await user.click(screen.getByRole('button', { name: 'see the sectors by their ETFs' }));
    expect(screen.getByRole('tab', { name: 'Rotation' })).toHaveAttribute('aria-selected', 'true');
  });
});
