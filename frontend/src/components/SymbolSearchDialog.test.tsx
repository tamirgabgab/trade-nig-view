import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { App } from '../App.tsx';
import { useChartStore } from '../store/chartStore.ts';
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

  it("lists a saved pair typed by a leg's display, and adds it with a toast (LP7)", async () => {
    const saved = {
      symbol: 'SYN:^GSPC_AAPL',
      display: '^GSPC/AAPL',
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
    await user.type(await screen.findByRole('combobox', { name: 'Symbol' }), 'spx/aapl');
    await waitFor(() => {
      expect(options()[0]).toContain('^GSPC/AAPL');
    });
    expect(options().join(' ')).not.toContain('(a new pair)');
    await user.keyboard('{Enter}');
    expect(useChartStore.getState().symbol).toBe('SYN:^GSPC_AAPL');
  });
});
