import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { WatchlistView } from '../api/watchlists.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { jsonResponse, QUOTES, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { Watchlist } from './Watchlist.tsx';

// XY4: the watchlist's columns, its sort and the one request for the screener's fields.

const VALUES = [
  { symbol: 'AAPL', time: '2026-11-20', values: { atr_pct: 3.1 }, reason: null, pending: false },
  { symbol: 'TSLA', time: '2026-11-20', values: { atr_pct: null }, reason: null, pending: false },
  {
    symbol: '^GSPC',
    time: '2026-11-19',
    values: { atr_pct: 1.2 },
    reason: "stale: its last bar is 19/11/2026, others' 20/11/2026",
    pending: false,
  },
  { symbol: 'GBPUSD=X', time: null, values: {}, reason: null, pending: true },
];

function lists(view?: WatchlistView) {
  return {
    watchlists: [
      {
        name: 'Mine',
        revision: 1,
        updated_at: '',
        schema_version: 1,
        sections: [
          { title: 'A', symbols: ['AAPL', 'TSLA', '^GSPC'] },
          { title: 'B', symbols: ['GBPUSD=X'] },
        ],
        ...(view === undefined ? {} : { view }),
      },
    ],
  };
}

interface Seen {
  values: URL[];
  saved: { view: WatchlistView }[];
}

function stub(view?: WatchlistView): Seen {
  const seen: Seen = { values: [], saved: [] };
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/watchlists': { body: lists(view) },
    '/api/watchlists/Mine': (_url, init) => {
      const body = JSON.parse(init?.body as string) as { view: WatchlistView };
      seen.saved.push(body);
      return jsonResponse({ ...lists(body.view).watchlists[0], revision: 2 });
    },
    '/api/screens/values': (url) => {
      seen.values.push(url);
      return jsonResponse(VALUES);
    },
  });
  return seen;
}

const symbolsIn = (section: string) => {
  const rows = screen.getAllByRole('row');
  const start = rows.findIndex((r) => r.textContent === section);
  const out: string[] = [];
  for (const row of rows.slice(start + 1)) {
    const symbol = row.getAttribute('data-symbol');
    if (symbol === null) break;
    out.push(symbol);
  }
  return out;
};

const ATR: WatchlistView = { columns: ['last', 'atr_pct'], sort: null };

beforeEach(() => {
  useSettingsStore.setState({ heatmap: 'off' });
  useWatchlistStore.setState({ active: 'Mine' });
  useChartStore.setState({ symbol: 'AAPL' });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Watchlist columns (XY4)', () => {
  it('shows the quotes alone and asks for no field until one is picked', async () => {
    const seen = stub();
    renderWithQuery(<Watchlist />);
    await screen.findByText('342.56');
    const headers = screen.getAllByRole('columnheader').map((h) => h.textContent);
    expect(headers).toEqual(['Symbol', 'Last 20 days', 'Last', 'Chg', 'Chg%']);
    expect(seen.values).toEqual([]);
  });

  it('asks once for every symbol of the list, and a sort asks nothing again', async () => {
    const seen = stub(ATR);
    renderWithQuery(<Watchlist />);
    const aapl = (await screen.findByText('3.10%')).closest('tr');
    expect(aapl).toHaveAttribute('data-symbol', 'AAPL');
    expect(seen.values).toHaveLength(1);
    const url = seen.values[0] as URL;
    expect(url.searchParams.get('symbols')?.split(',')).toEqual([
      'AAPL',
      'GBPUSD=X',
      'TSLA',
      '^GSPC',
    ]);
    expect(url.searchParams.getAll('fields')).toEqual(['atr_pct']);
    expect(screen.getAllByRole('columnheader').map((h) => h.textContent)).toEqual([
      'Symbol',
      'Last',
      'ATR%',
    ]);
    // A stale bar's value shows, with why; one never computed shows it is on its way.
    const spx = screen.getByText('1.20%');
    expect(spx).toHaveAttribute(
      'title',
      expect.stringContaining('stale: its last bar is 19/11/2026'),
    );
    const gbp = screen
      .getAllByRole('row')
      .find((r) => r.getAttribute('data-symbol') === 'GBPUSD=X');
    expect(within(gbp as HTMLElement).getByTitle('Computing…')).toHaveTextContent('…');

    await userEvent.click(screen.getByRole('button', { name: /^ATR%/ }));
    expect(symbolsIn('A')).toEqual(['^GSPC', 'AAPL', 'TSLA']);
    await waitFor(() => {
      expect(seen.saved.at(-1)?.view.sort).toEqual({ column: 'atr_pct', descending: false });
    });
    expect(seen.values).toHaveLength(1);
  });

  it('sorts within each section, an empty value last either way, then back to the list', async () => {
    stub(ATR);
    renderWithQuery(<Watchlist />);
    await screen.findByText('3.10%');
    const atr = () => screen.getByRole('button', { name: /^ATR%/ });
    expect(symbolsIn('A')).toEqual(['AAPL', 'TSLA', '^GSPC']);
    await userEvent.click(atr());
    expect(screen.getByRole('columnheader', { name: /ATR%/ })).toHaveAttribute(
      'aria-sort',
      'ascending',
    );
    expect(symbolsIn('A')).toEqual(['^GSPC', 'AAPL', 'TSLA']);
    expect(symbolsIn('B')).toEqual(['GBPUSD=X']); // the sections stay
    await userEvent.click(atr());
    expect(symbolsIn('A')).toEqual(['AAPL', '^GSPC', 'TSLA']);
    await userEvent.click(atr());
    expect(symbolsIn('A')).toEqual(['AAPL', 'TSLA', '^GSPC']);
  });

  it('a change of the view drops a symbol gone from the universe, as an edit does', async () => {
    const seen = stub(ATR);
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/watchlists': {
        body: {
          watchlists: [
            { ...lists(ATR).watchlists[0], sections: [{ title: 'A', symbols: ['AAPL', 'GONE'] }] },
          ],
        },
      },
      '/api/watchlists/Mine': (_url, init) => {
        const body = JSON.parse(init?.body as string) as { view: WatchlistView };
        seen.saved.push(body);
        return jsonResponse({ ...body, name: 'Mine', revision: 2 });
      },
      '/api/screens/values': () => jsonResponse(VALUES),
    });
    renderWithQuery(<Watchlist />);
    await screen.findByText('3.10%');
    await userEvent.click(screen.getByRole('button', { name: /^ATR%/ }));
    await waitFor(() => {
      expect(seen.saved).toHaveLength(1);
    });
    expect(seen.saved[0]).toMatchObject({ sections: [{ title: 'A', symbols: ['AAPL'] }] });
  });

  it('turns dragging off while sorted', async () => {
    stub({ ...ATR, sort: { column: 'symbol', descending: true } });
    renderWithQuery(<Watchlist />);
    await screen.findByText('3.10%');
    expect(symbolsIn('A')).toEqual(['TSLA', '^GSPC', 'AAPL']); // SPX, by its display name
    for (const row of screen.getAllByRole('row').filter((r) => r.hasAttribute('data-symbol'))) {
      expect(row).toHaveAttribute('draggable', 'false');
    }
  });

  it('picks columns from the header, the menu staying open, and saves them with the list', async () => {
    const seen = stub();
    renderWithQuery(<Watchlist />);
    await screen.findByText('342.56');
    await userEvent.click(screen.getByRole('button', { name: 'Watchlist columns' }));
    const menu = screen.getByRole('menu', { name: 'Watchlist columns' });
    await userEvent.click(within(menu).getByRole('menuitemcheckbox', { name: 'ATR %' }));
    await userEvent.click(
      within(menu).getByRole('menuitemcheckbox', { name: 'Last 20 days (sparkline)' }),
    );
    expect(within(menu).getByRole('menuitemcheckbox', { name: 'ATR %' })).toHaveAttribute(
      'aria-checked',
      'true',
    );
    await waitFor(() => {
      expect(seen.saved.at(-1)?.view).toEqual({
        columns: ['last', 'chg', 'chg_pct', 'atr_pct'],
        sort: null,
      });
    });
    expect(await screen.findByText('3.10%')).toBeInTheDocument();
    await userEvent.click(within(menu).getByRole('menuitem', { name: 'Reset columns' }));
    await waitFor(() => {
      expect(seen.saved.at(-1)?.view.columns).toEqual(['spark', 'last', 'chg', 'chg_pct']);
    });
  });
});
