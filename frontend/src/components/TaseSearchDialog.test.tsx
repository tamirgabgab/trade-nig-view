import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  defaultWatchlists,
  jsonResponse,
  QUOTES,
  renderWithQuery,
  stubApi,
  SYMBOLS,
} from '../test/render.tsx';
import { SymbolSearchDialog } from './SymbolSearchDialog.tsx';
import { TaseSearchDialog } from './TaseSearchDialog.tsx';

const ESLT = {
  symbol: 'ESLT.TA',
  display: 'ESLT.TA',
  name: 'Elbit Systems Ltd.',
  type: 'stock',
  group: 'Added',
  exchange: 'TASE',
  currency: 'ILS',
  timezone: 'Asia/Jerusalem',
  has_volume: true,
  decimals: 2,
  cash_hours: '09:59-17:14',
  friday_hours: '10:00-14:00',
};
const FOUND = [
  { symbol: 'ESLT.TA', name: 'Elbit Systems Ltd.', type: 'stock', known: false },
  { symbol: 'ELRL.TA', name: 'Elbit Real Estate Ltd.', type: 'stock', known: false },
  { symbol: 'TEVA.TA', name: 'Teva', type: 'stock', known: true },
];
const PREVIEW = {
  info: ESLT,
  first: '2002-08-12',
  last: '2026-12-17',
  bars: 6123,
  dropped: 44,
  open_days: 6400,
  unpriced_days: 277,
};

let added = false;
let lists = defaultWatchlists();
const sent: { method: string; path: string; body: unknown }[] = [];

function record(url: URL, init: RequestInit | undefined): unknown {
  const body: unknown = typeof init?.body === 'string' ? JSON.parse(init.body) : null;
  sent.push({ method: init?.method ?? 'GET', path: url.pathname + url.search, body });
  return body;
}

beforeEach(() => {
  added = false;
  lists = defaultWatchlists();
  sent.length = 0;
  stubApi({
    '/api/symbols': () => jsonResponse(added ? [...SYMBOLS, ESLT] : SYMBOLS),
    '/api/quotes': { body: QUOTES },
    '/api/watchlists': () => jsonResponse(lists),
    '/api/watchlists/Default': (url, init) => {
      const body = record(url, init) as { sections: unknown };
      return jsonResponse({ name: 'Default', revision: 1, updated_at: '', ...body });
    },
    '/api/symbols/tase': (url, init) => {
      record(url, init);
      return jsonResponse(FOUND);
    },
    '/api/symbols/tase/ESLT.TA': (url, init) => {
      record(url, init);
      return jsonResponse(PREVIEW);
    },
    '/api/symbols/tase/ELRL.TA': () =>
      jsonResponse(
        { detail: 'ELRL.TA is quoted in ILS, not agorot', status: 422, code: 'not_addable' },
        422,
      ),
    '/api/symbols/added': (url, init) => {
      record(url, init);
      added = true;
      return jsonResponse(ESLT, 201);
    },
    '/api/symbols/added/ESLT.TA': (url, init) => {
      record(url, init);
      added = false;
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
  useChartStore.setState({ symbol: 'AAPL' });
  useUiStore.setState({ modal: 'taseSearch', symbolSeed: '', toast: null });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const yahoo = () => sent.filter((s) => s.path.startsWith('/api/symbols/tase'));

describe('Find a Tel Aviv security (XY11b)', () => {
  it('asks Yahoo on Search only, and marks what the universe already holds', async () => {
    const user = userEvent.setup();
    renderWithQuery(<TaseSearchDialog />);
    const dialog = await screen.findByRole('dialog', { name: 'Find a Tel Aviv security' });
    await user.type(within(dialog).getByRole('textbox'), 'Elbit');
    expect(yahoo()).toEqual([]);
    await user.click(within(dialog).getByRole('button', { name: 'Search Yahoo' }));
    const results = await within(dialog).findByRole('list', { name: 'Tel Aviv securities found' });
    expect(yahoo()).toEqual([{ method: 'GET', path: '/api/symbols/tase?query=Elbit', body: null }]);
    expect(
      within(results)
        .getAllByRole('button')
        .map((b) => b.textContent),
    ).toEqual([
      'ESLT.TAElbit Systems Ltd.Share',
      'ELRL.TAElbit Real Estate Ltd.Share',
      'TEVA.TATevaIn the universe',
    ]);
    await user.click(within(results).getByRole('button', { name: /TEVA\.TA/ }));
    await user.click(within(dialog).getByRole('button', { name: 'Open TEVA.TA' }));
    expect(useChartStore.getState().symbol).toBe('TEVA.TA');
    expect(yahoo()).toHaveLength(1); // a known symbol is opened, not read from Yahoo
  });

  it('shows the picked share’s history, adds it to a watchlist and undoes both', async () => {
    const user = userEvent.setup();
    renderWithQuery(<TaseSearchDialog />);
    const dialog = await screen.findByRole('dialog', { name: 'Find a Tel Aviv security' });
    await user.type(within(dialog).getByRole('textbox'), 'Elbit{Enter}');
    await user.click(await within(dialog).findByRole('button', { name: /^ESLT\.TA/ }));
    const card = await within(dialog).findByRole('region', { name: 'ESLT.TA' });
    await within(card).findByText('Elbit Systems Ltd.');
    expect(card).toHaveTextContent('Daily bars6,123, 2002-08-12 to 2026-12-17');
    expect(card).toHaveTextContent('Agorot on Yahoo, shown in shekels with 2 decimals');
    expect(card).toHaveTextContent('Days with no price277 of 6,400 open days');
    expect(card).toHaveTextContent('Bars dropped44 (an open outside the day’s range, such as');
    expect(within(card).getByRole('combobox')).toHaveValue('Default');
    await user.click(within(card).getByRole('button', { name: 'Add ESLT.TA' }));

    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });
    expect(useChartStore.getState().symbol).toBe('ESLT.TA');
    const put = sent.find((s) => s.method === 'PUT');
    expect(sent.find((s) => s.method === 'POST')?.body).toEqual({ symbol: 'ESLT.TA' });
    expect(JSON.stringify(put?.body)).toContain('ESLT.TA');
    const toast = useUiStore.getState().toast;
    expect(toast?.message).toBe('Added ESLT.TA to the universe and “Default”');

    sent.length = 0;
    toast?.action?.run();
    await waitFor(() => {
      expect(sent.map((s) => s.method)).toEqual(['PUT', 'DELETE']);
    });
    expect(JSON.stringify(sent[0]?.body)).not.toContain('ESLT.TA');
    expect(sent[1]?.path).toBe('/api/symbols/added/ESLT.TA');
  });

  it('adds to no watchlist when None is picked', async () => {
    const user = userEvent.setup();
    useUiStore.setState({ modal: 'taseSearch', symbolSeed: 'Elbit' });
    renderWithQuery(<TaseSearchDialog />);
    await user.click(await screen.findByRole('button', { name: /^ESLT\.TA/ }));
    await user.selectOptions(await screen.findByRole('combobox'), 'None');
    await user.click(screen.getByRole('button', { name: 'Add ESLT.TA' }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Added ESLT.TA to the universe');
    });
    expect(sent.some((s) => s.method === 'PUT')).toBe(false);
  });

  it('asks Yahoo again when Search is pressed after a failure, the text unchanged', async () => {
    let calls = 0;
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/watchlists': () => jsonResponse(lists),
      '/api/symbols/tase': () => {
        calls += 1;
        return jsonResponse({ detail: 'Yahoo rate limit', status: 503 }, 503);
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<TaseSearchDialog />);
    const dialog = await screen.findByRole('dialog', { name: 'Find a Tel Aviv security' });
    await user.type(within(dialog).getByRole('textbox'), 'Elbit{Enter}');
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('Yahoo rate limit');
    await user.click(within(dialog).getByRole('button', { name: 'Search Yahoo' }));
    await waitFor(() => {
      expect(calls).toBe(2);
    });
  });

  it('says why a result may not be added, and offers no Add', async () => {
    const user = userEvent.setup();
    useUiStore.setState({ modal: 'taseSearch', symbolSeed: 'Elbit' });
    renderWithQuery(<TaseSearchDialog />);
    await user.click(await screen.findByRole('button', { name: /^ELRL\.TA/ }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'ELRL.TA is quoted in ILS, not agorot',
    );
    expect(screen.queryByRole('button', { name: /^Add/ })).not.toBeInTheDocument();
  });
});

describe('Removing an added symbol (XY11b)', () => {
  const open = async () => {
    added = true;
    useUiStore.setState({ modal: 'symbols', symbolSeed: 'ESLT' });
    renderWithQuery(<SymbolSearchDialog />);
    return screen.findByRole('button', { name: 'Remove ESLT.TA' });
  };

  it('is offered for an added symbol only, and undone by adding it again', async () => {
    const user = userEvent.setup();
    await user.click(await open());
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Removed ESLT.TA from the universe');
    });
    expect(sent.map((s) => [s.method, s.path])).toEqual([['DELETE', '/api/symbols/added/ESLT.TA']]);
    useUiStore.getState().toast?.action?.run();
    await waitFor(() => {
      expect(sent.at(-1)).toEqual({
        method: 'POST',
        path: '/api/symbols/added',
        body: { symbol: 'ESLT.TA' },
      });
    });
  });

  it('is refused while the symbol is used, saying where', async () => {
    stubApi({
      '/api/symbols': { body: [...SYMBOLS, ESLT] },
      '/api/quotes': { body: QUOTES },
      '/api/symbols/added/ESLT.TA': () =>
        jsonResponse(
          {
            detail: 'ESLT.TA is used by the watchlist “Mine”: remove it from them first',
            status: 409,
            code: 'symbol_in_use',
          },
          409,
        ),
    });
    const user = userEvent.setup();
    await user.click(await open());
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe(
        'ESLT.TA is used by the watchlist “Mine”: remove it from them first',
      );
    });
    expect(useUiStore.getState().toast?.action).toBeNull();
  });

  it('is refused while the symbol is open on the chart', async () => {
    useChartStore.setState({ symbol: 'ESLT.TA' });
    const user = userEvent.setup();
    await user.click(await open());
    expect(useUiStore.getState().toast?.message).toBe(
      'ESLT.TA is open on the chart: open another symbol first',
    );
    expect(sent).toEqual([]);
  });

  it('is not offered for a curated symbol', async () => {
    useUiStore.setState({ modal: 'symbols', symbolSeed: 'AAPL' });
    renderWithQuery(<SymbolSearchDialog />);
    await screen.findByRole('dialog');
    expect(screen.queryByRole('button', { name: /^Remove/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Find a Tel Aviv security…' })).toBeInTheDocument();
  });
});
