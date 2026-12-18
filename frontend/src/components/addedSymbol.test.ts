import { QueryClient, QueryObserver } from '@tanstack/react-query';
import { waitFor } from '@testing-library/react';

import type { SymbolInfo } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { defaultWatchlists, jsonResponse, stubApi } from '../test/render.tsx';
import { addToUniverse, removeFromUniverse } from './addedSymbol.ts';

const ESLT = {
  symbol: 'ESLT.TA',
  display: 'ESLT.TA',
  name: 'Elbit Systems Ltd.',
  type: 'stock',
  group: 'Added',
  exchange: 'TASE',
};
const sent: string[] = [];
let listAnswer = 200;
let deleteAnswer = 204;

beforeEach(() => {
  sent.length = 0;
  listAnswer = 200;
  deleteAnswer = 204;
  stubApi({
    '/api/symbols': { body: [] },
    '/api/watchlists': () => jsonResponse(defaultWatchlists()),
    '/api/watchlists/Default': (_url, init) => {
      const body = JSON.parse(init?.body as string) as { sections: { symbols: string[] }[] };
      const has = body.sections.some((s) => s.symbols.includes('ESLT.TA'));
      sent.push(`PUT ${has ? 'with' : 'without'}`);
      return listAnswer === 200
        ? jsonResponse({ name: 'Default', revision: 1, updated_at: '', ...body })
        : jsonResponse({ detail: 'Default changed elsewhere', status: 409 }, 409);
    },
    '/api/symbols/added': () => {
      sent.push('POST');
      return jsonResponse(ESLT, 201);
    },
    '/api/symbols/added/ESLT.TA': () => {
      sent.push('DELETE');
      return deleteAnswer === 204
        ? Promise.resolve(new Response(null, { status: 204 }))
        : jsonResponse({ detail: 'ESLT.TA is used by 1 alert: remove it', status: 409 }, 409);
    },
  });
  useUiStore.setState({ toast: null });
  useChartStore.setState({ symbol: 'AAPL', compare: [] });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });

describe('Adding and removing a Tel Aviv security (XY11b)', () => {
  it('keeps an add whose watchlist save failed, says so and still offers Undo', async () => {
    listAnswer = 409;
    await addToUniverse(client(), 'ESLT.TA', 'Default');
    const toast = useUiStore.getState().toast;
    expect(toast?.message).toBe(
      'Added ESLT.TA to the universe; “Default” was not changed: Default changed elsewhere',
    );
    sent.length = 0;
    toast?.action?.run();
    await waitFor(() => {
      expect(sent).toEqual(['DELETE']);
    });
  });

  it('puts the watchlist back when the Undo’s removal is refused', async () => {
    await addToUniverse(client(), 'ESLT.TA', 'Default');
    deleteAnswer = 409;
    sent.length = 0;
    useUiStore.getState().toast?.action?.run();
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('ESLT.TA is used by 1 alert: remove it');
    });
    expect(sent).toEqual(['PUT without', 'DELETE', 'PUT with']);
  });

  it('puts the chart back on the symbol it showed before, then undoes the add', async () => {
    useChartStore.setState({ symbol: 'AAPL', compare: [] });
    await addToUniverse(client(), 'ESLT.TA', null);
    useChartStore.getState().setSymbol('ESLT.TA'); // the card opens it
    sent.length = 0;
    useUiStore.getState().toast?.action?.run();
    await waitFor(() => {
      expect(sent).toEqual(['DELETE']);
    });
    expect(useChartStore.getState().symbol).toBe('AAPL');
  });

  it('refuses the Undo while the added symbol is compared on the chart', async () => {
    useChartStore.setState({ symbol: 'AAPL', compare: [] });
    await addToUniverse(client(), 'ESLT.TA', null);
    useChartStore.setState({ compare: ['ESLT.TA'] });
    sent.length = 0;
    useUiStore.getState().toast?.action?.run();
    expect(useUiStore.getState().toast?.message).toBe(
      'ESLT.TA is open on the chart: open another symbol first',
    );
    expect(sent).toEqual([]);
  });

  it('does not ask Yahoo again for a search still on screen', async () => {
    const queries = client();
    const search = vi.fn(() => Promise.resolve([]));
    const observer = new QueryObserver(queries, {
      queryKey: ['tase-search', 'Elbit'],
      queryFn: search,
      staleTime: Infinity,
    });
    const stop = observer.subscribe(() => undefined);
    await waitFor(() => {
      expect(search).toHaveBeenCalledTimes(1);
    });
    await addToUniverse(queries, 'ESLT.TA', null);
    expect(search).toHaveBeenCalledTimes(1);
    stop();
  });

  it('makes the search and the preview ask again after a removal', async () => {
    const queries = client();
    queries.setQueryData(['tase-search', 'Elbit'], []);
    queries.setQueryData(['tase-preview', 'ESLT.TA'], null);
    await removeFromUniverse(queries, ESLT as SymbolInfo);
    expect(queries.getQueryState(['tase-search', 'Elbit'])?.isInvalidated).toBe(true);
    expect(queries.getQueryState(['tase-preview', 'ESLT.TA'])?.isInvalidated).toBe(true);
  });
});
