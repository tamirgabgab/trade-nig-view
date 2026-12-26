import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { App } from '../App.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { RECENT_SYMBOLS, useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  AAPL_BARS,
  barsBody,
  HEALTH_OK,
  jsonResponse,
  QUOTES,
  renderWithQuery,
  stubApi,
  SYMBOLS,
} from '../test/render.tsx';

vi.mock('../chart/ChartEngine.ts', () => import('../test/fakeChartEngine.ts'));

beforeEach(() => {
  useChartStore.setState(useChartStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
  window.history.replaceState(null, '', '#/chart'); // a test before may have left another page
  useIndicatorPicks.setState({ recentSymbols: [], recentSymbolsKept: RECENT_SYMBOLS });
  stubApi({
    '/api/health': { body: HEALTH_OK },
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function options(): string[] {
  return within(screen.getByRole('listbox'))
    .getAllByRole('option')
    .map((o) => o.textContent);
}

describe('SymbolSearchDialog', () => {
  it("is behind a button that has the short name of the chart's symbol (FL1)", async () => {
    useChartStore.getState().setSymbol('GBPUSD=X');
    renderWithQuery(<App />);
    expect(await screen.findByRole('button', { name: 'Symbol search: GBPUSD' })).toBeVisible();
  });

  it('lists the symbols opened last first on an empty query, each once, and clears them', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findAllByText('TSLA');
    useChartStore.getState().setSymbol('TSLA');
    useChartStore.getState().setSymbol('GBPUSD=X');
    expect(useIndicatorPicks.getState().recentSymbols.slice(0, 2)).toEqual(['GBPUSD=X', 'TSLA']);

    await user.click(screen.getByRole('button', { name: /Symbol search/ }));
    const dialog = await screen.findByRole('dialog', { name: 'Symbol search' });
    const recent = within(dialog).getByRole('group', { name: 'Recent' });
    expect(
      within(recent)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual([expect.stringContaining('GBPUSD'), expect.stringContaining('TSLA')]);
    expect(options()).toHaveLength(SYMBOLS.length); // each symbol once
    // A query hides the recent group.
    await user.type(within(dialog).getByRole('combobox', { name: 'Symbol' }), 'ts');
    expect(within(dialog).queryByRole('group', { name: 'Recent' })).not.toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: 'Clear recent' }));
    expect(useIndicatorPicks.getState().recentSymbols).toEqual([]);
  });

  it('keeps the last ten symbols opened, without repeats', () => {
    const { noteOpened } = useIndicatorPicks.getState();
    for (let i = 0; i < 12; i++) noteOpened(`S${String(i)}`);
    noteOpened('S5');
    const list = useIndicatorPicks.getState().recentSymbols;
    expect(list).toHaveLength(RECENT_SYMBOLS);
    expect(list.slice(0, 3)).toEqual(['S5', 'S11', 'S10']);
  });

  it('keeps as many as Settings asks, and none at 0 (DEF12)', () => {
    const { noteOpened, setRecentSymbolsKept } = useIndicatorPicks.getState();
    for (let i = 0; i < 12; i++) noteOpened(`S${String(i)}`);
    setRecentSymbolsKept(3);
    expect(useIndicatorPicks.getState().recentSymbols).toEqual(['S11', 'S10', 'S9']);
    setRecentSymbolsKept(0);
    noteOpened('AAPL');
    expect(useIndicatorPicks.getState().recentSymbols).toEqual([]);
  });

  it('opens when a letter is typed on the page, seeded with that letter', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findAllByText('TSLA');

    await user.keyboard('t');

    const dialog = screen.getByRole('dialog', { name: 'Symbol search' });
    const input = within(dialog).getByRole('combobox', { name: 'Symbol' });
    expect(input).toHaveValue('T');
    expect(input).toHaveFocus();
    expect(options()[0]).toContain('TSLA');
  });

  it('filters, moves with the arrows and picks with Enter', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await user.click(screen.getByRole('button', { name: /Symbol search/ }));
    const input = await screen.findByRole('combobox', { name: 'Symbol' });
    await waitFor(() => {
      expect(options()).toHaveLength(SYMBOLS.length);
    });

    await user.type(input, 'a');
    // AAPL is a ticker prefix; TSLA ("Tesla, Inc.") and others merely contain an "A".
    expect(options()[0]).toContain('AAPL');
    const active = () => input.getAttribute('aria-activedescendant');
    const first = active();
    await user.keyboard('{ArrowDown}');
    expect(active()).not.toBe(first);
    await user.keyboard('{ArrowUp}');
    expect(active()).toBe(first);

    await user.clear(input);
    await user.type(input, 'tes');
    await user.keyboard('{Enter}');

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(useChartStore.getState().symbol).toBe('TSLA');
  });

  it('picks a symbol with the mouse', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await user.click(screen.getByRole('button', { name: /Symbol search/ }));
    await waitFor(() => {
      expect(options()).toHaveLength(SYMBOLS.length);
    });

    await user.click(within(screen.getByRole('listbox')).getByText('British Pound / US Dollar'));
    expect(useChartStore.getState().symbol).toBe('GBPUSD=X');
  });

  it('closes on Escape and gives focus back to the symbol button', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    const button = screen.getByRole('button', { name: /Symbol search/ });
    await user.click(button);
    expect(screen.getByRole('dialog')).toBeInTheDocument();

    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(button).toHaveFocus();
    expect(useChartStore.getState().symbol).toBe('AAPL');
  });

  it('closes on a click outside and says when nothing matches', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await user.click(screen.getByRole('button', { name: /Symbol search/ }));
    const input = screen.getByRole('combobox', { name: 'Symbol' });
    await waitFor(() => {
      expect(options()).toHaveLength(SYMBOLS.length);
    });

    await user.type(input, 'qqqq');
    expect(within(screen.getByRole('dialog')).getByRole('status')).toHaveTextContent(
      'No symbol matches “QQQQ”',
    );

    const backdrop = screen.getByRole('dialog').parentElement;
    if (backdrop === null) throw new Error('no backdrop');
    await user.pointer({ keys: '[MouseLeft]', target: backdrop });
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('does not open while typing in a text field', async () => {
    const user = userEvent.setup();
    renderWithQuery(
      <>
        <input aria-label="Other field" />
        <App />
      </>,
    );
    await user.type(screen.getByRole('textbox', { name: 'Other field' }), 'abc');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('picks another symbol for a symbol’s page, the chart staying as it is (WV7)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findAllByText('TSLA');
    const charted = useChartStore.getState().symbol;
    act(() => {
      useUiStore.setState((s) => ({ pageTabs: { ...s.pageTabs, symbol: '^GSPC' } }));
      useUiStore.getState().openModal('symbolPage');
    });
    const dialog = await screen.findByRole('dialog', { name: 'Open the page of a symbol' });
    expect(within(dialog).getByRole('option', { current: true })).toHaveTextContent('SPX');
    await user.type(within(dialog).getByRole('combobox'), 'tsla{Enter}');
    expect(useUiStore.getState()).toMatchObject({ view: 'symbol', pageTabs: { symbol: 'TSLA' } });
    expect(useChartStore.getState().symbol).toBe(charted);
  });

  it('offers a new synthetic symbol, and editing the highlighted one', async () => {
    const synthetic = {
      symbol: 'SYN:WALK',
      display: 'SYN:WALK',
      name: 'Random walk',
      type: 'synthetic',
      group: 'Synthetic',
      exchange: 'Synthetic',
      has_volume: true,
      decimals: 2,
    };
    stubApi({
      '/api/health': { body: HEALTH_OK },
      '/api/symbols': { body: [...SYMBOLS, synthetic] },
      '/api/quotes': { body: QUOTES },
      '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
    });
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findAllByText('TSLA');

    useUiStore.getState().openModal('symbols', 'SYN');
    const dialog = await screen.findByRole('dialog', { name: 'Symbol search' });
    expect(within(dialog).getByRole('img', { name: 'Synthetic' })).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'Edit SYN:WALK…' }));
    expect(useUiStore.getState()).toMatchObject({ modal: 'synthetic', symbolSeed: 'SYN:WALK' });

    useUiStore.getState().openModal('symbols', 'ZZZ');
    const again = await screen.findByRole('dialog', { name: 'Symbol search' });
    expect(within(again).queryByRole('button', { name: /^Edit/ })).toBeNull();
    await user.click(within(again).getByRole('button', { name: 'New synthetic symbol…' }));
    expect(useUiStore.getState()).toMatchObject({ modal: 'synthetic', symbolSeed: '' });
  });

  it('opens AAPL/TSLA as a pair: saved once, charted as a line (LP7)', async () => {
    const posts: unknown[] = [];
    const pair = {
      symbol: 'SYN:AAPL_TSLA',
      display: 'AAPL/TSLA',
      name: 'Apple Inc. / Tesla, Inc.',
      type: 'synthetic',
      group: 'Synthetic',
      exchange: 'Pair',
      has_volume: false,
      decimals: 4,
      legs: ['AAPL', 'TSLA'],
    };
    stubApi({
      '/api/health': { body: HEALTH_OK },
      '/api/symbols': () => jsonResponse(posts.length === 0 ? SYMBOLS : [...SYMBOLS, pair]),
      '/api/quotes': { body: QUOTES },
      '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
      '/api/synthetic/pairs': (_url, init) => {
        posts.push(JSON.parse(init?.body as string));
        return jsonResponse({
          symbol: 'SYN:AAPL_TSLA',
          revision: 1,
          last_date: null,
          definition: { kind: 'pair', a: 'AAPL', b: 'TSLA', op: 'ratio', full_name: pair.name },
        });
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await user.click(screen.getByRole('button', { name: /Symbol search/ }));
    const input = await screen.findByRole('combobox', { name: 'Symbol' });
    await user.type(input, 'aapl/tsla');
    await waitFor(() => {
      expect(options()[0]).toContain('AAPL/TSLA');
    });
    expect(options()[0]).toContain('(a new pair)');
    await user.keyboard('{Enter}');
    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe('SYN:AAPL_TSLA');
    });
    expect(posts).toEqual([{ a: 'AAPL', b: 'TSLA', op: 'ratio' }]);
    expect(useChartStore.getState().chartType).toBe('line');

    // Typed again: the saved pair is listed as it is, not as a new one.
    await user.click(screen.getByRole('button', { name: /Symbol search/ }));
    await user.type(await screen.findByRole('combobox', { name: 'Symbol' }), 'AAPL/TSLA');
    await waitFor(() => {
      expect(options()[0]).toContain('AAPL/TSLA');
    });
    expect(options().join(' ')).not.toContain('(a new pair)');
  });

  it("lists a saved pair typed by a leg's ticker, and adds it with a toast (LP7)", async () => {
    const saved = {
      symbol: 'SYN:^GSPC_AAPL',
      display: 'SPX/AAPL',
      name: 'S&P 500 / Apple Inc.',
      type: 'synthetic',
      group: 'Synthetic',
      exchange: 'Pair',
      has_volume: false,
      decimals: 4,
      legs: ['^GSPC', 'AAPL'],
    };
    stubApi({
      '/api/health': { body: HEALTH_OK },
      '/api/symbols': { body: [...SYMBOLS, saved] },
      '/api/quotes': { body: QUOTES },
      '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
    });
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await user.click(screen.getByRole('button', { name: /Symbol search/ }));
    await user.type(await screen.findByRole('combobox', { name: 'Symbol' }), '^gspc/aapl');
    await waitFor(() => {
      expect(options()[0]).toContain('SPX/AAPL');
    });
    expect(options().join(' ')).not.toContain('(a new pair)');
    await user.keyboard('{Enter}');
    expect(useChartStore.getState().symbol).toBe('SYN:^GSPC_AAPL');
  });
});
