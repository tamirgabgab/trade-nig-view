import { act, fireEvent, screen } from '@testing-library/react';

import type { WatchlistView } from '../api/watchlists.ts';
import { useChartStore } from '../store/chartStore.ts';
import { recordHistory, useHistoryStore } from '../store/historyStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { QUOTES, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { Watchlist } from './Watchlist.tsx';

// FL1: flipping through the watchlist from the keyboard. The list: AAPL, TSLA, ^GSPC | GBPUSD=X.

/** The list on screen with `charted` on the chart, its prices in; the clock then stands still. */
async function show(charted: string, view?: WatchlistView) {
  useChartStore.setState({ symbol: charted });
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/watchlists': {
      body: {
        watchlists: [
          {
            name: 'Mine',
            revision: 1,
            updated_at: '',
            sections: [
              { title: 'A', symbols: ['AAPL', 'TSLA', 'GONE', '^GSPC'] },
              { title: 'B', symbols: ['GBPUSD=X'] },
            ],
            ...(view === undefined ? {} : { view }),
          },
        ],
      },
    },
  });
  const shown = renderWithQuery(
    <>
      <p data-testid="news" style={{ overflowY: 'auto' }}>
        News
      </p>
      <Watchlist />
    </>,
  );
  await screen.findByText('342.56');
  vi.useFakeTimers();
  return shown;
}

/** Press a key where the focus is; true when the watchlist took it. */
const press = (key: string, init: KeyboardEventInit = {}) =>
  !fireEvent.keyDown(document.activeElement ?? document.body, { key, ...init });
const wait = (ms: number) => {
  act(() => {
    vi.advanceTimersByTime(ms);
  });
};
const row = (symbol: string) =>
  document.querySelector(`tr[data-symbol="${symbol}"]`) as HTMLElement;
const symbols = (rows: string) =>
  [...document.querySelectorAll(rows)].map((r) => r.getAttribute('data-symbol'));
const marked = () => symbols('tr[aria-current="true"]');
const stops = () => symbols('tr[data-symbol][tabindex="0"]');
const charted = () => useChartStore.getState().symbol;

beforeEach(() => {
  useSettingsStore.setState({ heatmap: 'off' });
  useWatchlistStore.setState({ active: 'Mine', ahead: null });
  useUiStore.setState(useUiStore.getInitialState());
  useReplayStore.setState({ mode: 'off' });
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  useReplayStore.setState({ mode: 'off' });
  useUiStore.setState(useUiStore.getInitialState());
});

describe('Flipping through the watchlist (FL1)', () => {
  it('moves the marked row at once, with the focus and in view; the chart follows after 150 ms', async () => {
    await show('AAPL');
    const scrolled = vi.spyOn(Element.prototype, 'scrollIntoView');
    row('AAPL').focus();
    expect(press('ArrowDown')).toBe(true);
    expect(marked()).toEqual(['TSLA']);
    expect(row('TSLA')).toHaveClass('active');
    expect(row('TSLA')).toHaveFocus();
    expect(scrolled.mock.contexts).toEqual([row('TSLA')]);
    wait(149);
    expect(charted()).toBe('AAPL');
    wait(1);
    expect(charted()).toBe('TSLA');
    expect(marked()).toEqual(['TSLA']);
    // Enter does not wait.
    press('ArrowUp');
    press('Enter');
    expect(charted()).toBe('AAPL');
  });

  it('charts only where a held key stops, and stops at the ends of the list', async () => {
    await show('AAPL');
    const opened: string[] = [];
    const off = useChartStore.subscribe((s) => opened.push(s.symbol));
    row('AAPL').focus();
    for (let i = 0; i < 3; i += 1) {
      press('ArrowDown', { repeat: true });
      wait(33);
    }
    press('ArrowDown');
    expect(marked()).toEqual(['GBPUSD=X']);
    wait(150);
    expect(opened).toEqual(['GBPUSD=X']);
    press('Home');
    press('ArrowUp');
    expect(marked()).toEqual(['AAPL']);
    press('End');
    expect(marked()).toEqual(['GBPUSD=X']);
    wait(150);
    expect(opened).toEqual(['GBPUSD=X']);
    // Back where the chart is: nothing is left ahead of it (the next symbol opened is no flip).
    expect(useWatchlistStore.getState().ahead).toBeNull();
    off();
  });

  it('goes on by Space and Shift+Space after a click on the chart, not on a panel’s text', async () => {
    await show('AAPL');
    expect(press(' ')).toBe(true);
    expect(marked()).toEqual(['TSLA']);
    expect(document.body).toHaveFocus();
    press(' ', { shiftKey: true });
    expect(marked()).toEqual(['AAPL']);

    const news = screen.getByTestId('news');
    Object.defineProperty(news, 'scrollHeight', { value: 900 }); // jsdom has no layout
    fireEvent.pointerDown(news);
    expect(press(' ')).toBe(false);
    fireEvent.pointerDown(document.body);
    expect(press(' ')).toBe(true);
    expect(marked()).toEqual(['TSLA']);
  });

  it('goes on by Alt+↓ and Alt+↑ with a toolbar button focused, which keeps the focus', async () => {
    await show('AAPL');
    const button = screen.getByRole('button', { name: 'Watchlist columns' });
    button.focus();
    expect(press(' ')).toBe(false);
    press('ArrowDown', { altKey: true });
    press('ArrowDown', { altKey: true });
    expect(marked()).toEqual(['^GSPC']);
    press('ArrowUp', { altKey: true });
    expect(marked()).toEqual(['TSLA']);
    expect(button).toHaveFocus();
  });

  it('follows the order on screen: sorted, every section in turn', async () => {
    await show('GBPUSD=X', { columns: ['last'], sort: { column: 'symbol', descending: true } });
    const seen: (string | null)[] = [];
    for (let i = 0; i < 4; i += 1) {
      press(' ', { shiftKey: true });
      seen.push(...marked());
    }
    expect(seen).toEqual(['AAPL', '^GSPC', 'TSLA', 'TSLA']); // AAPL, SPX, TSLA from the end
  });

  it('starts at the focused row, else at the first, when the list lacks the charted symbol', async () => {
    await show('NVDA');
    expect(marked()).toEqual([]);
    expect(stops()).toEqual(['AAPL']);
    row('TSLA').focus();
    press('ArrowDown');
    expect(marked()).toEqual(['^GSPC']);
    act(() => {
      useWatchlistStore.setState({ ahead: null });
      row('^GSPC').blur();
    });
    press(' ');
    expect(marked()).toEqual(['AAPL']);
  });

  it('is one Tab stop, the marked row', async () => {
    await show('TSLA');
    expect(stops()).toEqual(['TSLA']);
    press(' ');
    expect(stops()).toEqual(['^GSPC']);
  });

  it('is off in a replay, where every row is a Tab stop, and one started meanwhile goes on', async () => {
    await show('AAPL');
    row('AAPL').focus();
    press('ArrowDown');
    act(() => {
      useReplayStore.setState({ mode: 'picking' });
    });
    wait(150);
    expect(charted()).toBe('AAPL');
    expect(marked()).toEqual(['AAPL']);
    for (const key of ['ArrowDown', ' ', 'End']) expect(press(key)).toBe(false);
    expect(press('ArrowDown', { altKey: true })).toBe(false);
    expect(marked()).toEqual(['AAPL']);
    expect(stops()).toEqual(['AAPL', 'TSLA', '^GSPC', 'GBPUSD=X']);
  });

  it('is silent while a dialog is open', async () => {
    await show('AAPL');
    act(() => {
      useUiStore.getState().openModal('shortcuts');
    });
    expect(press(' ')).toBe(false);
    expect(marked()).toEqual(['AAPL']);
  });

  it('gives way to a symbol picked meanwhile, and stops with the list', async () => {
    const { unmount } = await show('AAPL');
    press(' ');
    fireEvent.click(row('GBPUSD=X'));
    expect(marked()).toEqual(['GBPUSD=X']);
    wait(150);
    expect(charted()).toBe('GBPUSD=X');
    press(' ', { shiftKey: true });
    expect(marked()).toEqual(['^GSPC']);
    unmount();
    wait(150);
    expect(charted()).toBe('GBPUSD=X');
    expect(useWatchlistStore.getState().ahead).toBeNull();
  });

  it('is one undo step a run, back to where it began', async () => {
    await show('AAPL');
    useHistoryStore.setState({ past: [], future: [] });
    const stop = recordHistory();
    for (let i = 0; i < 2; i += 1) {
      press(' ');
      wait(5000);
    }
    expect(charted()).toBe('^GSPC');
    expect(useHistoryStore.getState().past).toHaveLength(1);
    act(() => {
      useHistoryStore.getState().undo();
    });
    expect(charted()).toBe('AAPL');
    expect(marked()).toEqual(['AAPL']);
    stop();
  });

  it('marks the heatmap’s tile too, which carries the symbol menu', async () => {
    useSettingsStore.setState({ heatmap: 'normal' });
    await show('AAPL');
    press(' ');
    const tile = screen.getByRole('button', { name: /^TSLA/ });
    expect(tile).toHaveAttribute('aria-current', 'true');
    expect(tile).toHaveAttribute('data-symbol-menu', 'TSLA');
    expect(screen.getByRole('button', { name: /^AAPL/ })).not.toHaveAttribute('aria-current');
  });

  it('Ctrl+Space picks the row the keyboard is on, for one action on several (WV3)', async () => {
    await show('AAPL');
    fireEvent.click(row('TSLA'), { ctrlKey: true });
    expect(charted()).toBe('AAPL');
    row('AAPL').focus();
    expect(press(' ', { ctrlKey: true })).toBe(true);
    wait(5000);
    expect(charted()).toBe('AAPL');
    expect(screen.getByRole('toolbar', { name: 'Selected symbols' })).toHaveTextContent('2');
    // The list is still one Tab stop.
    for (const box of screen.getAllByRole('checkbox'))
      expect(box).toHaveAttribute('tabindex', '-1');
    press(' ', { ctrlKey: true });
    expect(screen.getByRole('checkbox', { name: 'Select AAPL' })).not.toBeChecked();
    expect(screen.getByRole('checkbox', { name: 'Select TSLA' })).toBeChecked();
  });
});
