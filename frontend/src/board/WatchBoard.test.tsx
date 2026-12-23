import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { RETRY_MS } from '../api/board.ts';
import { setSymbolNames } from '../components/symbolName.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { boardCondition, boardRow, boardSnapshot } from '../test/boardBody.ts';
import { FakeEventSource } from '../test/fakeEventSource.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { usePlaneStore } from '../store/planeStore.ts';
import { useSchematicStore } from '../store/schematicStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { WatchBoard } from './WatchBoard.tsx';

const WATCHER = {
  ...PRICE_ALERT,
  id: 'w1',
  title: 'Above SMA',
  rule: {
    kind: 'watcher',
    interval: '1h',
    scope: { watchlist: 'Tech' },
    filters: {
      indicators: [{ id: 'sma', params: { length: 20 } }],
      groups: [
        {
          op: 'and',
          rows: [{ left: { field: 'price' }, op: 'gt', right: { indicator: 0, output: 'ma' } }],
        },
      ],
    },
  },
};

const HOLDS = { met: 1, needed: 0, deciding: null };
const A = boardRow({ symbol: 'AAPL', interval: '1h' });
const M = boardRow({ symbol: 'MSFT', ...HOLDS, state: 'met', interval: '1h', hold_in: 1 });
const puts: { url: string; body: unknown }[] = [];

function stream(): FakeEventSource {
  const source = FakeEventSource.opened.at(-1);
  if (source === undefined) throw new Error('no stream');
  return source;
}

const symbols = () =>
  within(screen.getByRole('region', { name: 'Watch board rows' }))
    .getAllByRole('row')
    .slice(1)
    .map((r) => within(r).getAllByRole('cell')[1]?.textContent);

beforeEach(() => {
  FakeEventSource.opened = [];
  puts.length = 0;
  vi.stubGlobal('EventSource', FakeEventSource);
  useIndicatorStore.setState({ instances: [], seq: 0 });
  stubApi({
    '/api/alerts': { body: alertsBody(1, [], [WATCHER]) },
    '/api/board/w1/AAPL': (url, init) => {
      puts.push({ url: url.pathname, body: JSON.parse(init?.body as string) });
      return jsonResponse(WATCHER);
    },
  });
});

describe('the Watch board', () => {
  it('shows the snapshot closest to firing first, then only the rows that changed', async () => {
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([A, M]));
    });
    expect(await screen.findByText('MSFT')).toBeInTheDocument();
    expect(symbols()).toEqual(['MSFT', 'AAPL']);
    expect(screen.getByText('2.00 · 1.25σ · 0.50 ATR')).toBeInTheDocument();
    expect(screen.getByText('Price > SMA 20')).toBeInTheDocument(); // what blocks AAPL
    act(() => {
      stream().emit('changes', { seq: 4, rows: [{ ...A, ...HOLDS, state: 'fired' }] });
    });
    expect(symbols()).toEqual(['AAPL', 'MSFT']);
    act(() => {
      stream().emit('changes', { seq: 5, removed: [M.key] });
    });
    expect(symbols()).toEqual(['AAPL']);
  });

  it('writes a symbol’s name everywhere, and gives its button the symbol’s menu (FL1)', async () => {
    setSymbolNames([{ symbol: '^GSPC', display: 'SPX' }]);
    const user = userEvent.setup();
    const { container } = renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([boardRow({ symbol: '^GSPC' })]));
    });
    const symbol = await screen.findByRole('button', { name: 'SPX' });
    expect(symbol).toHaveAttribute('data-symbol-menu', '^GSPC');
    expect(screen.getByRole('button', { name: 'Schematic: Above SMA on SPX' })).toBeEnabled();
    expect(screen.getByRole('button', { name: 'Mute SPX on Telegram' })).toBeEnabled();
    await user.click(screen.getByRole('button', { name: 'Not met' }));
    expect(screen.getByRole('region', { name: 'Above SMA on SPX' })).toBeInTheDocument();
    symbol.removeAttribute('data-symbol-menu');
    expect(container.innerHTML).not.toContain('^GSPC');
    await user.click(symbol);
    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe('^GSPC');
    });
  });

  it('opens a row’s Logic analyzer on its symbol; a Python strategy has none (LK9)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([{ ...A, strategy: true }, M]));
    });
    const button = (symbol: string) =>
      screen.getByRole('button', { name: `Logic analyzer: Above SMA on ${symbol}` });
    await screen.findByText('MSFT');
    expect(button('AAPL')).toBeDisabled();
    await user.click(button('MSFT'));
    await waitFor(() => {
      expect(useLaneStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w1' });
    });
    expect(useChartStore.getState()).toMatchObject({ symbol: 'MSFT', interval: '1h' });
  });

  it('opens a row in the Phase plane on its symbol; a Python strategy has none (LK10)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([{ ...A, strategy: true }, M]));
    });
    const button = (symbol: string) =>
      screen.getByRole('button', { name: `Phase plane: Above SMA on ${symbol}` });
    await screen.findByText('MSFT');
    expect(button('AAPL')).toBeDisabled();
    await user.click(button('MSFT'));
    expect(usePlaneStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w1' });
    expect(useChartStore.getState().symbol).toBe('MSFT');
    expect(useUiStore.getState()).toMatchObject({ view: 'chart', sidebarTab: 'plane' });
  });

  it('shows where a state machine stands and what it remembers; it has no plane (LK14, LK15)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatchBoard className={undefined} />);
    const machine = {
      state: 'Pullback',
      bars: 3,
      left: 17,
      after: 'Idle',
      remembered: [{ name: 'level', value: 101.5, price: true }],
    };
    act(() => {
      stream().emit('snapshot', boardSnapshot([{ ...A, machine }]));
    });
    const row = await screen.findByRole('row', { name: /AAPL/ });
    expect(row).toHaveTextContent('Pullback (17 bars left)');
    const button = (view: string) =>
      within(row).getByRole('button', { name: `${view}: Above SMA on AAPL` });
    expect(button('Phase plane')).toBeDisabled();
    expect(button('Schematic')).toBeEnabled();
    expect(button('Logic analyzer')).toBeEnabled();
    await user.click(within(row).getByRole('button', { name: 'Pullback (17 bars left)' }));
    expect(screen.getByText(/In Pullback, entered 3 bars ago/)).toHaveTextContent(
      'After 17 more bars it goes to Idle.',
    );
    expect(
      within(screen.getByRole('table', { name: 'Remembered values' })).getByRole('row', {
        name: '@level 101.50',
      }),
    ).toBeInTheDocument();
    act(() => {
      stream().emit('snapshot', boardSnapshot([{ ...A, machine: { state: null } }]));
    });
    expect(await screen.findByText(/Its state is not known yet/)).toBeInTheDocument();
  });

  it('opens a row as a schematic on its symbol; a Python strategy has none (LK12)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([{ ...A, strategy: true }, M]));
    });
    const button = (symbol: string) =>
      screen.getByRole('button', { name: `Schematic: Above SMA on ${symbol}` });
    await screen.findByText('MSFT');
    expect(button('AAPL')).toBeDisabled();
    await user.click(button('MSFT'));
    expect(useSchematicStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w1' });
    expect(useChartStore.getState().symbol).toBe('MSFT');
    expect(useUiStore.getState()).toMatchObject({ view: 'chart', sidebarTab: 'schematic' });
  });

  it('filters by state and says so when no row is left', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([A, M]));
    });
    await screen.findByText('MSFT');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Filter by state' }), 'met');
    expect(symbols()).toEqual(['MSFT']);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Filter by state' }), 'fired');
    await user.click(screen.getByRole('button', { name: 'Clear filters' }));
    expect(symbols()).toEqual(['MSFT', 'AAPL']);
  });

  it('pauses and mutes one row, and opens its symbol with the watcher’s indicators', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([A]));
    });
    await user.click(await screen.findByRole('button', { name: 'Pause AAPL' }));
    await user.click(screen.getByRole('button', { name: 'Mute AAPL on Telegram' }));
    expect(puts).toEqual([
      { url: '/api/board/w1/AAPL', body: { paused: true } },
      { url: '/api/board/w1/AAPL', body: { muted: true } },
    ]);
    // The watcher's rule, read again if the alerts were read before it was saved.
    await user.click(screen.getByRole('button', { name: 'AAPL' }));
    await waitFor(() => {
      expect(useUiStore.getState().view).toBe('chart');
    });
    expect(useChartStore.getState().symbol).toBe('AAPL');
    expect(useChartStore.getState().interval).toBe('1h');
    expect(useIndicatorStore.getState().instances.map((i) => [i.id, i.params])).toEqual([
      ['sma', { length: 20 }],
    ]);
  });

  it('shows a row’s conditions, and an empty board explains what puts a row there', async () => {
    const user = userEvent.setup();
    const { unmount } = renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([A]));
    });
    await user.click(await screen.findByRole('button', { name: 'Not met' }));
    const table = screen.getByRole('table', { name: 'Conditions' });
    expect(within(table).getByText('Price > SMA 20')).toBeInTheDocument();
    expect(within(table).getByText('98.00')).toBeInTheDocument();
    unmount();
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([]));
    });
    expect(await screen.findByText(/No active watchers/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Create watcher' })).toBeInTheDocument();
    // ER4: the sketch of rows above it is still, not a loader.
    expect(screen.queryByRole('status')).toBeNull();
  });

  it('says when the stream is lost', async () => {
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([A]));
      stream().emit('error', {});
    });
    expect(await screen.findByText(/lost its connection/)).toBeInTheDocument();
  });

  it('opens a stream the browser gave up on again, and takes its fresh snapshot', () => {
    vi.useFakeTimers();
    try {
      renderWithQuery(<WatchBoard className={undefined} />);
      const first = stream();
      act(() => {
        first.close(); // an HTTP error while the backend restarts: the browser stops retrying
        first.emit('error', {});
      });
      expect(FakeEventSource.opened).toHaveLength(1);
      act(() => {
        vi.advanceTimersByTime(RETRY_MS);
      });
      expect(FakeEventSource.opened).toHaveLength(2);
      act(() => {
        stream().emit('snapshot', boardSnapshot([A]));
      });
      expect(screen.getByText('AAPL')).toBeInTheDocument();
      expect(screen.queryByText(/lost its connection/)).not.toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it('writes a sector’s value by its name', async () => {
    const user = userEvent.setup();
    const sector = boardCondition({
      label: 'Sector in {Energy}',
      left: 3,
      right: null,
      kind: 'number',
      value_text: 'Utilities',
    });
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([{ ...A, conditions: [sector] }]));
    });
    await user.click(await screen.findByRole('button', { name: 'Not met' }));
    const table = screen.getByRole('table', { name: 'Conditions' });
    expect(within(table).getByText('Utilities')).toBeInTheDocument();
    expect(within(table).queryByText('3.00')).not.toBeInTheDocument();
  });

  it('opens a rule’s gates: the group’s score, an expression’s parts, and the one that blocks', async () => {
    const user = userEvent.setup();
    const part = (depth: number, label: string, met: boolean) =>
      boardCondition({ group: 1, depth, label, met });
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit(
        'snapshot',
        boardSnapshot([
          {
            ...A,
            deciding: 3,
            groups: [
              { label: 'all of', met: true, score: null, kind: 'count' },
              { label: 'score of at least 2.00', met: false, score: 1.5, kind: 'number' },
            ],
            conditions: [
              boardCondition({ met: true }),
              part(0, 'close > 1 or close > 2', false),
              part(1, 'close > 1', false),
              part(1, 'close > 2', false),
            ],
          },
        ]),
      );
    });
    await user.click(await screen.findByRole('button', { name: 'Not met' }));
    const rows = within(screen.getByRole('table', { name: 'Conditions' })).getAllByRole('row');
    const text = rows.slice(1).map((r) => r.textContent);
    expect(text).toHaveLength(5); // an "all of" group has no line of its own
    expect(text[1]).toBe('2score of at least 2.001.50—No——');
    expect(text.map((t) => t.includes('Blocks'))).toEqual([false, false, false, false, true]);
    expect(within(rows[4] as HTMLElement).getByRole('rowheader').style.paddingLeft).toBe('1rem');
  });
});
