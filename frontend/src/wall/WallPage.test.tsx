import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { useLiveStore } from '../api/live.ts';
import type { WallChart } from '../api/wall.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useScreenerDraft } from '../store/screenerDraftStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { openWall, useWallStore } from '../store/wallStore.ts';
import { jsonResponse, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { WallPage } from './WallPage.tsx';

/** jsdom has no layout: the test says which cards are near the screen. */
const observers: { element: Element; tell: IntersectionObserverCallback }[] = [];
class Observer {
  private readonly tell: IntersectionObserverCallback;
  constructor(tell: IntersectionObserverCallback) {
    this.tell = tell;
  }
  observe(element: Element) {
    observers.push({ element, tell: this.tell });
  }
  disconnect() {
    /* nothing kept that a test asks for */
  }
}
const show = (...symbols: string[]) => {
  act(() => {
    for (const { element, tell } of observers) {
      const symbol = element.querySelector('[data-symbol-menu]')?.getAttribute('data-symbol-menu');
      const isIntersecting = symbols.includes(symbol ?? '');
      tell([{ isIntersecting } as IntersectionObserverEntry], {} as IntersectionObserver);
    }
  });
};

/** AAPL: 100 now, 80 at the range's start; TSLA 200 from 250; SPX 50 from 40. */
const PRICES: Record<string, { last: number; day: number; base: number }> = {
  AAPL: { last: 100, day: 1, base: 80 },
  TSLA: { last: 200, day: 3, base: 250 },
  '^GSPC': { last: 50, day: -2, base: 40 },
};

const chart = (symbol: string, points: boolean, over: Partial<WallChart> = {}): WallChart => {
  const { last, base } = PRICES[symbol] ?? { last: 1, base: 1 };
  return {
    symbol,
    base,
    change: last / base - 1,
    since: null,
    low: Math.min(last, base),
    high: Math.max(last, base),
    closes: points ? [base, last] : [],
    candles: [],
    pending: false,
    error: null,
    ...over,
  };
};

const asked: string[] = [];
let failing = false;
let over: Record<string, Partial<WallChart>> = {};

function open(symbols = ['AAPL', 'TSLA', '^GSPC'], accounts = jsonResponse({ watchlists: [] })) {
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/watchlists': {
      body: {
        watchlists: [
          {
            name: 'Mine',
            revision: 1,
            updated_at: '',
            schema_version: 1,
            sections: [{ title: 'All', symbols }],
          },
        ],
      },
    },
    '/api/watchlists/holdings': () => accounts,
    '/api/quotes': (url) =>
      jsonResponse(
        (url.searchParams.get('symbols') ?? '').split(',').map((symbol) => ({
          symbol,
          time: '2026-11-24',
          last: PRICES[symbol]?.last ?? null,
          change: 1,
          change_pct: PRICES[symbol]?.day ?? null,
          stale: false,
          error: null,
          pending: false,
          spark: [],
        })),
      ),
    '/api/wall': (url) => {
      const { range, points, symbols: list } = Object.fromEntries(url.searchParams);
      asked.push(`${range ?? ''} ${points === 'true' ? 'points' : 'numbers'} ${list ?? ''}`);
      if (failing) return jsonResponse({ detail: 'No bars today' }, 500);
      return jsonResponse((list ?? '').split(',').map((s) => chart(s, points === 'true', over[s])));
    },
    '/api/ledger/holdings': {
      body: {
        holdings: [
          {
            account_id: 1,
            account: 'Leumi',
            symbol: 'AAPL',
            chart_symbol: 'AAPL',
            has_bars: true,
            model: false,
            currency: 'USD',
            units: 10,
            cost: 900,
            cost_ils: null,
          },
        ],
        cash: [],
      },
    },
  });
  return renderWithQuery(<WallPage className={undefined} />);
}

const card = async (name: string) => {
  const list = await screen.findByRole('list', { name: /^Charts/ });
  return within(list)
    .getAllByRole('listitem')
    .find((li) => li.querySelector('strong')?.textContent === name) as HTMLElement;
};
const order = () =>
  within(screen.getByRole('list', { name: /^Charts/ }))
    .getAllByRole('listitem')
    .map((li) => li.querySelector('strong')?.textContent);

beforeEach(() => {
  vi.stubGlobal('IntersectionObserver', Observer);
  observers.length = 0;
  asked.length = 0;
  over = {};
  failing = false;
  useWallStore.setState(useWallStore.getInitialState());
  useScreenerDraft.setState(useScreenerDraft.getInitialState());
  useLiveStore.setState(useLiveStore.getInitialState());
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

describe('the wall of charts (WV4)', () => {
  it('asks for the charts of the cards on the screen alone, together, and draws them', async () => {
    open();
    const aapl = await card('AAPL');
    expect(asked).toEqual([]);

    show('AAPL', 'TSLA');
    await waitFor(() => {
      expect(aapl.querySelector('svg')).not.toBeNull();
    });
    expect(asked).toEqual(['6M points AAPL,TSLA']);
    expect(within(aapl).getByText('+25.00%')).toBeInTheDocument();
    expect(within(await card('TSLA')).getByText('−20.00%')).toBeInTheDocument();
    expect((await card('SPX')).querySelector('svg')).toBeNull();

    // Scrolled on: only the new card is asked for, and what left the screen is not drawn.
    show('TSLA', '^GSPC');
    await waitFor(() => {
      expect(asked).toEqual(['6M points AAPL,TSLA', '6M points ^GSPC']);
    });
    expect(aapl.querySelector('svg')).toBeNull();
    // Its change stays: a number does not go away with the drawing.
    expect(within(aapl).getByText('+25.00%')).toBeInTheDocument();
  });

  it('sorts by today, by the range over the whole list, and by name', async () => {
    const user = userEvent.setup();
    open();
    await card('AAPL');
    await waitFor(() => {
      expect(screen.getByText('+3.00%')).toBeInTheDocument();
    });
    expect(order()).toEqual(['AAPL', 'TSLA', 'SPX']);
    const sort = screen.getByRole('combobox', { name: 'Sort' });
    await user.selectOptions(sort, 'Change today');
    expect(order()).toEqual(['TSLA', 'AAPL', 'SPX']);
    await user.selectOptions(sort, 'Name');
    expect(order()).toEqual(['AAPL', 'SPX', 'TSLA']);
    expect(asked).toEqual([]);

    // No card is on the screen: the order is of the numbers of the whole list.
    await user.selectOptions(sort, 'Change over 6M');
    await waitFor(() => {
      expect(order()).toEqual(['AAPL', 'SPX', 'TSLA']);
    });
    expect(asked).toEqual(['6M numbers AAPL,TSLA,^GSPC']);
  });

  it('keeps the order while a price is live, and its two numbers agree', async () => {
    const user = userEvent.setup();
    open();
    const spx = await card('SPX');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Sort' }), 'Change over 6M');
    show('^GSPC');
    await waitFor(() => {
      expect(order()).toEqual(['AAPL', 'SPX', 'TSLA']);
    });
    act(() => {
      const time = Date.now() / 1000 + 60;
      useLiveStore.setState({
        prices: { '^GSPC': { price: 60, regular: true, day: '2026-11-25', time } },
      } as never);
    });
    expect(await within(spx).findByText('60.00')).toBeInTheDocument();
    expect(await within(spx).findByText('+50.00%')).toBeInTheDocument(); // 60 / 40
    expect(order()).toEqual(['AAPL', 'SPX', 'TSLA']);
  });

  it('marks the average cost of a held symbol, unless amounts are hidden', async () => {
    open();
    const aapl = await card('AAPL');
    show('AAPL', 'TSLA');
    expect(await within(aapl).findByText('Cost')).toBeInTheDocument(); // 90, between 80 and 100
    expect(within(aapl).getByText('Above your average cost')).toBeInTheDocument();
    expect(within(await card('TSLA')).queryByText(/cost/i)).toBeNull();

    act(() => {
      useSettingsStore.setState((s) => ({ privacy: { ...s.privacy, hide_amounts: true } }));
    });
    expect(within(aapl).queryByText(/cost/i)).toBeNull();
  });

  it('says what is missing: a short history, one downloading, one with no data', async () => {
    over = {
      AAPL: { change: null, since: '2026-10-01' },
      TSLA: { base: null, change: null, low: null, high: null, closes: [], pending: true },
      '^GSPC': { base: null, change: null, low: null, high: null, closes: [], error: 'No data' },
    };
    open();
    const aapl = await card('AAPL');
    show('AAPL', 'TSLA', '^GSPC');
    expect(await within(aapl).findByText(/^Since .*2026/)).toBeInTheDocument();
    expect(aapl.querySelector('svg')).not.toBeNull();
    expect(within(await card('TSLA')).getByText('Downloading its history…')).toBeInTheDocument();
    expect(within(await card('SPX')).getByText('No data')).toBeInTheDocument();
  });

  it('sets all on one scale from the whole list, and says who has no percent', async () => {
    const user = userEvent.setup();
    over = { '^GSPC': { base: -40, change: null, low: -50, high: 50 } }; // a pair's spread
    open();
    const tsla = await card('TSLA');
    show('TSLA', '^GSPC');
    const top = () => tsla.querySelector('path[data-dir]')?.getAttribute('d')?.split(/[ L]/)[1];
    await waitFor(() => {
      expect(top()).toBe('4.00'); // alone, its highest price is at the card's top
    });
    await user.click(screen.getByRole('button', { name: 'Same scale' }));
    // −20% to +25% over the list: its start, 0%, is 25 of 45 from the top.
    await waitFor(() => {
      expect(top()).toBe('55.11');
    });
    expect(asked.at(-1)).toBe('6M numbers AAPL,TSLA,^GSPC');
    expect(within(await card('SPX')).getByText(/it has no percent/)).toBeInTheDocument();
  });

  it('charts a card on a click, and picks it with Ctrl for the bar', async () => {
    const user = userEvent.setup();
    open();
    const tsla = await card('TSLA');
    await user.keyboard('{Control>}');
    await user.click(within(tsla).getByRole('button'));
    await user.keyboard('{/Control}');
    expect(within(tsla).getByRole('checkbox', { name: 'Select TSLA' })).toBeChecked();
    // The picked ones alone on the wall.
    const bar = screen.getByRole('toolbar', { name: 'Selected symbols' });
    await user.click(within(bar).getByRole('button', { name: 'Wall' }));
    expect(order()).toEqual(['TSLA']);
    expect(screen.queryByRole('toolbar', { name: 'Selected symbols' })).toBeNull();

    await user.click(within(await card('TSLA')).getByRole('button'));
    expect(useUiStore.getState().view).toBe('chart');
    expect(useChartStore.getState()).toMatchObject({ symbol: 'TSLA', interval: '1D' });
  });

  it('opens the Screener where it has no result, and follows the result it has', async () => {
    const user = userEvent.setup();
    useWallStore.setState({ source: { kind: 'screener' } });
    open();
    await user.click(await screen.findByRole('button', { name: 'Open screener' }));
    expect(useUiStore.getState().view).toBe('screener');
    act(() => {
      useScreenerDraft.setState({ result: { rows: [{ symbol: 'TSLA' }] } } as never);
    });
    await waitFor(() => {
      expect(order()).toEqual(['TSLA']);
    });
  });

  it('shows the active watchlist for one that is gone, and 200 cards at most', async () => {
    useWallStore.setState({ source: { kind: 'watchlist', name: 'Deleted' } });
    open(Array.from({ length: 230 }, (_, i) => `S${String(i)}`));
    expect(await screen.findByText('The first 200 of its 230 symbols.')).toBeInTheDocument();
    expect(order()).toHaveLength(200);
    expect(screen.getByRole('combobox', { name: 'List' })).toHaveDisplayValue('Mine');
  });

  it('waits for an account’s holdings, and says when they cannot be read', async () => {
    useWallStore.setState({ source: { kind: 'watchlist', name: 'Holdings: Leumi' } });
    let answer: (r: Response) => void = () => undefined;
    open(undefined, new Promise((resolve) => (answer = resolve)));
    expect(await screen.findByRole('option', { name: 'Mine' })).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Loading the list…');
    answer(new Response('{"detail":"the ledger is locked"}', { status: 500 }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not read this list');
  });
});

describe('the wall as it was left', () => {
  it('is read back with what it does not know put right', async () => {
    localStorage.setItem(
      'chartlab.wall',
      JSON.stringify({
        version: 1,
        state: {
          source: { kind: 'symbols', name: 'Picked', symbols: ['AAPL', 3] },
          range: '10Y',
          size: 'large',
          sort: 'nothing',
          sameScale: 1,
        },
      }),
    );
    await useWallStore.persist.rehydrate();
    expect(useWallStore.getState()).toEqual({
      source: { kind: 'symbols', name: 'Picked', symbols: ['AAPL'] },
      range: '6M',
      size: 'large',
      sort: 'list',
      sameScale: false,
    });
  });

  it('draws nothing of a symbol whose bar replay is on, nor its numbers (WV9)', async () => {
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL' });
    open();
    const aapl = await card('AAPL');
    show('AAPL', 'TSLA');
    const tsla = await card('TSLA');
    await waitFor(() => {
      expect(tsla.querySelector('svg')).not.toBeNull();
    });
    await userEvent.click(screen.getByRole('button', { name: 'Same scale' }));
    await waitFor(() => {
      expect(asked).toEqual(['6M points TSLA', '6M numbers TSLA,^GSPC']);
    });
    expect(aapl).toHaveTextContent('Its chart waits until the bar replay ends.');
    expect(aapl.querySelector('svg')).toBeNull();
    act(() => {
      useReplayStore.getState().exit();
    });
    await waitFor(() => {
      expect(aapl.querySelector('svg')).not.toBeNull();
    });
  });

  it('keeps a good chart as it is when a later read fails (WV9)', async () => {
    const { client } = open(['AAPL']);
    const aapl = await card('AAPL');
    show('AAPL');
    await waitFor(() => {
      expect(aapl.querySelector('svg')).not.toBeNull();
    });
    failing = true;
    await act(() => client.refetchQueries({ queryKey: ['wall'] }));
    expect(client.getQueryState(['wall', '6M', 'AAPL'])?.status).toBe('error');
    expect(aapl.querySelector('svg')).not.toBeNull();
    expect(aapl).not.toHaveTextContent('No bars today');
  });

  it('is opened on a list by its button', () => {
    openWall({ kind: 'holdings' });
    expect(useWallStore.getState().source).toEqual({ kind: 'holdings' });
    expect(useUiStore.getState().view).toBe('wall');
  });
});
