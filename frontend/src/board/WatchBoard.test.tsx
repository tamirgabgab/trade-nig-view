import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { RETRY_MS } from '../api/board.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { boardRow, boardSnapshot } from '../test/boardBody.ts';
import { FakeEventSource } from '../test/fakeEventSource.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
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

const A = boardRow({ symbol: 'AAPL', pct: 2, interval: '1h' });
const M = boardRow({ symbol: 'MSFT', pct: -1, state: 'met', met: 1, interval: '1h' });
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
    expect(screen.getByText('2.00% · 0.50 ATR')).toBeInTheDocument();
    act(() => {
      stream().emit('changes', { seq: 4, rows: [{ ...A, pct: -3, met: 1, state: 'fired' }] });
    });
    expect(symbols()).toEqual(['AAPL', 'MSFT']);
    act(() => {
      stream().emit('changes', { seq: 5, removed: [M.key] });
    });
    expect(symbols()).toEqual(['AAPL']);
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
    const sector = {
      group: 0,
      label: 'Sector in {Energy}',
      left: 3,
      right: null,
      kind: 'number' as const,
      met: false,
      pct: null,
      atr: null,
      note: null,
      value_text: 'Utilities',
    };
    renderWithQuery(<WatchBoard className={undefined} />);
    act(() => {
      stream().emit('snapshot', boardSnapshot([{ ...A, conditions: [sector] }]));
    });
    await user.click(await screen.findByRole('button', { name: 'Not met' }));
    const table = screen.getByRole('table', { name: 'Conditions' });
    expect(within(table).getByText('Utilities')).toBeInTheDocument();
    expect(within(table).queryByText('3.00')).not.toBeInTheDocument();
  });
});
