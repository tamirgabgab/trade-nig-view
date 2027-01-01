import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { App } from './App.tsx';
import { newDrawing } from './drawings/manager.ts';
import { useChartStore } from './store/chartStore.ts';
import { useDrawingStore } from './store/drawingStore.ts';
import { useReplayStore } from './store/replayStore.ts';
import { useSettingsStore } from './store/settingsStore.ts';
import { useThemeStore } from './store/themeStore.ts';
import { useUiStore } from './store/uiStore.ts';
import { liveEngine } from './test/fakeChartEngine.ts';
import {
  AAPL_BARS,
  barsBody,
  HEALTH_OK,
  QUOTES,
  renderWithQuery,
  stubApi,
  SYMBOLS,
} from './test/render.tsx';

vi.mock('./chart/ChartEngine.ts', () => import('./test/fakeChartEngine.ts'));

beforeEach(() => {
  useChartStore.setState(useChartStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
  useThemeStore.setState({ theme: 'dark' });
  useDrawingStore.setState({ tool: null, lastTool: {}, magnet: 'off' });
  stubApi({
    '/api/health': { body: HEALTH_OK },
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.removeItem('chartlab.phone');
});

describe('App shell', () => {
  it('switches between the dark and light theme and repaints the chart', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    expect(document.documentElement.dataset['theme']).toBe('dark');

    await user.click(screen.getByRole('button', { name: 'Switch to light theme' }));
    expect(document.documentElement.dataset['theme']).toBe('light');
    expect(liveEngine().themes).toBe(1);
    expect(JSON.parse(localStorage.getItem('chartlab.theme') ?? '{}')).toMatchObject({
      state: { theme: 'light' },
    });

    await user.click(screen.getByRole('button', { name: 'Switch to dark theme' }));
    expect(document.documentElement.dataset['theme']).toBe('dark');
  });

  it('writes every number again at once when Settings › Numbers changes (DEF1)', async () => {
    renderWithQuery(<App />);
    const legend = await screen.findByLabelText('Price legend');
    await waitFor(() => {
      expect(legend.textContent).toMatch(/\d\.\d{2}(?!\d)/);
    });
    expect(document.documentElement.dataset['gains']).toBe('on');
    const { numbers } = useSettingsStore.getState();
    act(() => {
      useSettingsStore.getState().set({
        numbers: { ...numbers, price: 'fixed', priceDigits: 4, colorGains: false },
      });
    });
    expect(legend.textContent).toMatch(/\d\.\d{4}(?!\d)/);
    expect(document.documentElement.dataset['gains']).toBe('off');
    act(() => {
      useSettingsStore.getState().set({ numbers });
    });
  });

  it('renders the five layout regions', () => {
    renderWithQuery(<App />);

    expect(screen.getByRole('toolbar', { name: 'App toolbar' })).toBeInTheDocument();
    expect(screen.getByRole('toolbar', { name: 'Drawing tools' })).toBeInTheDocument();
    expect(screen.getByRole('main', { name: 'Chart' })).toBeInTheDocument();
    expect(
      screen.getByRole('complementary', { name: 'Watchlist and details' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('contentinfo', { name: 'Chart range and scale' })).toBeInTheDocument();
  });

  it('takes the controls under the planner out of the Tab order (V6-5)', async () => {
    renderWithQuery(<App />);
    const hidden = [
      screen.getByRole('button', { name: 'Cross cursor' }),
      screen.getByRole('button', { name: 'Show data window' }),
      screen.getByRole('button', { name: 'Logarithmic scale' }),
      screen.getByRole('main', { name: 'Chart' }).firstElementChild,
    ];
    for (const el of hidden) expect(el?.closest('[inert]')).toBeNull();
    act(() => {
      useUiStore.getState().setView('planner');
    });
    await screen.findByRole('region', { name: 'Planner' });
    for (const el of hidden) expect(el?.closest('[inert]')).not.toBeNull();
    expect(screen.getByRole('button', { name: 'Planner' }).closest('[inert]')).toBeNull();
    act(() => {
      useUiStore.getState().setView('chart');
    });
    for (const el of hidden) expect(el?.closest('[inert]')).toBeNull();
  });

  it('on the phone has its own frame, and asks for no page that is not for it (PH1, PH2)', async () => {
    localStorage.setItem('chartlab.phone', '1');
    renderWithQuery(<App />);
    expect(await screen.findByRole('navigation', { name: 'Views' })).toBeInTheDocument();
    expect(screen.queryByRole('toolbar', { name: 'Drawing tools' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Settings' })).not.toBeInTheDocument();
    act(() => {
      useUiStore.getState().setView('planner'); // an old link
    });
    expect(
      await screen.findByText('Planner is not on the phone. Open it on the computer.'),
    ).toBeInTheDocument();
    act(() => {
      useUiStore.getState().setView('chart'); // the address too: the next test starts from it
    });
  });

  it('gives every button an accessible name', () => {
    renderWithQuery(<App />);

    for (const button of screen.getAllByRole('button')) {
      expect(button).toHaveAccessibleName();
    }
  });

  it('selects one drawing tool at a time, and back to the cursor', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    const toolbar = screen.getByRole('toolbar', { name: 'Drawing tools' });
    const cursor = within(toolbar).getByRole('button', { name: 'Cross cursor' });
    const trend = within(toolbar).getByRole('button', { name: 'Trend line' });

    expect(cursor).toHaveAttribute('aria-pressed', 'true');
    await user.click(trend);
    expect(trend).toHaveAttribute('aria-pressed', 'true');
    expect(cursor).toHaveAttribute('aria-pressed', 'false');

    // The group's arrow lists its tools; picking one makes it the group's button.
    await user.click(within(toolbar).getByRole('button', { name: 'Trend line tools: all tools' }));
    await user.click(screen.getByRole('menuitemradio', { name: /^Horizontal line/ }));
    const horizontal = within(toolbar).getByRole('button', { name: 'Horizontal line' });
    expect(horizontal).toHaveAttribute('aria-pressed', 'true');

    await user.click(cursor);
    expect(horizontal).toHaveAttribute('aria-pressed', 'false');
  });

  it('toggles magnet mode', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    const magnet = screen.getByRole('button', { name: 'Magnet mode' });

    await user.click(magnet);
    expect(magnet).toHaveAttribute('aria-pressed', 'true');
    await user.click(magnet);
    expect(magnet).toHaveAttribute('aria-pressed', 'false');
  });

  it('keeps log and percent scale mutually exclusive', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    const log = screen.getByRole('button', { name: 'Logarithmic scale' });
    const percent = screen.getByRole('button', { name: 'Percent scale' });

    await user.click(log);
    await user.click(percent);

    expect(percent).toHaveAttribute('aria-pressed', 'true');
    expect(log).toHaveAttribute('aria-pressed', 'false');
  });

  it('marks exactly one visible-range button as selected', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    const group = screen.getByRole('group', { name: 'Visible range' });

    await user.click(within(group).getByRole('button', { name: '5 years' }));

    const pressed = within(group)
      .getAllByRole('button')
      .filter((button) => button.getAttribute('aria-pressed') === 'true');
    expect(pressed.map((button) => button.textContent)).toEqual(['5Y']);
  });

  it('lists watchlist sections from the API', async () => {
    renderWithQuery(<App />);
    const table = await within(screen.getByRole('complementary')).findByRole('grid');

    for (const title of ['Indices', 'Stocks', 'Forex']) {
      expect(within(table).getByText(title)).toBeInTheDocument();
    }
    expect(within(table).getByText('AAPL')).toBeInTheDocument();
  });

  it('shows the selected symbol on the symbol button', async () => {
    renderWithQuery(<App />);
    expect(await screen.findByRole('button', { name: 'Symbol search: AAPL' })).toBeInTheDocument();
  });

  it('removes all drawings from the trash menu after a confirmation, with undo', async () => {
    const user = userEvent.setup();
    const line = newDrawing(
      'trend_line',
      [
        { time: 1, price: 10 },
        { time: 2, price: 11 },
      ],
      'a',
    );
    stubApi({
      '/api/health': { body: HEALTH_OK },
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
      '/api/drawings/AAPL': { body: { symbol: 'AAPL', revision: 1, drawings: [line] } },
    });
    renderWithQuery(<App />);
    await waitFor(() => {
      expect(useDrawingStore.getState().drawings).toHaveLength(1);
    });

    await user.click(screen.getByRole('button', { name: 'Remove objects' }));
    await user.click(screen.getByRole('menuitem', { name: 'Remove 1 drawing…' }));
    const confirm = screen.getByRole('alertdialog', { name: 'Remove all drawings?' });
    await user.click(within(confirm).getByRole('button', { name: 'Remove 1 drawing' }));
    expect(useDrawingStore.getState().drawings).toEqual([]);

    const toast = screen.getByText('Removed 1 drawing').closest('div');
    if (toast === null) throw new Error('no toast');
    await user.click(within(toast).getByRole('button', { name: 'Undo' }));
    expect(useDrawingStore.getState().drawings).toEqual([line]);
  });

  it('applies chart settings live: time zone, volume, last-price line, candle colours', async () => {
    const user = userEvent.setup();
    useSettingsStore.setState({
      timeZone: 'Asia/Jerusalem',
      upColor: null,
      downColor: null,
      lastPriceLine: true,
      volume: true,
    });
    renderWithQuery(<App />);
    await user.click(screen.getByRole('button', { name: 'Settings' }));
    const dialog = await screen.findByRole('dialog', { name: 'Settings' }); // loaded on first opening (OP1)
    await user.click(within(dialog).getByRole('tab', { name: 'Dates & time' }));
    await user.selectOptions(within(dialog).getByLabelText('Time zone'), 'UTC');
    expect(screen.getByTitle('Chart time zone: UTC')).toBeInTheDocument();
    // A date setting re-labels the chart's crosshair and time axis (DEF2).
    const refreshes = liveEngine().timeLabelRefreshes;
    await user.selectOptions(within(dialog).getByLabelText('Date format'), 'iso');
    expect(liveEngine().timeLabelRefreshes).toBe(refreshes + 1);
    await user.click(within(dialog).getByRole('tab', { name: 'Chart' }));
    await user.click(within(dialog).getByRole('checkbox', { name: 'Volume' }));
    await user.click(within(dialog).getByRole('checkbox', { name: 'Last price line' }));
    fireEvent.change(within(dialog).getByLabelText('Up'), { target: { value: '#2962ff' } });
    expect(liveEngine().display).toMatchObject({
      upColor: '#2962ff',
      downColor: null,
      lastPriceLine: false,
      volume: false,
      quietVolume: true,
      fontSize: 12,
      watermark: expect.stringMatching(/ · 1D$/) as unknown,
      synthetic: false,
    });
    await user.click(within(dialog).getByRole('button', { name: 'Reset colors' }));
    expect(liveEngine().display?.upColor).toBeNull();
  });

  it('replays the bars: pick a start bar, step with Shift+→, interval locked, exit', async () => {
    const user = userEvent.setup();
    useReplayStore.getState().exit();
    renderWithQuery(<App />);
    const close = () => screen.getByLabelText('Price legend').querySelector('[data-field="C"]');
    await waitFor(() => {
      expect(close()).toHaveTextContent('342.56');
    });

    // A drawing tool stays active: the click that picks the start must not draw.
    useDrawingStore.getState().setTool('horizontal_line', 'lines');
    await user.click(screen.getByRole('button', { name: 'Replay' }));
    expect(screen.getByRole('toolbar', { name: 'Bar replay' })).toHaveTextContent('Click a bar');
    // The pointer on the first bar marks it; a click starts the replay there.
    act(() => {
      liveEngine().hover(0); // the crosshair on the first bar
    });
    expect(liveEngine().replayPick).toBe(0);
    // The bar under the click (one bar per 10 px in the fake chart), not the last hover.
    fireEvent.pointerDown(liveEngine().element(), { button: 0, clientX: 3 });
    fireEvent.pointerUp(window, { button: 0, clientX: 3 });
    expect(useDrawingStore.getState().drawings).toEqual([]);
    act(() => {
      liveEngine().hover(null);
    });
    await waitFor(() => {
      expect(liveEngine().calls.at(-1)?.bars).toHaveLength(1);
    });
    expect(close()).toHaveTextContent('344.10');
    expect(screen.getByRole('button', { name: '1 week' })).toBeDisabled();
    // Locked in the store too (palette, undo): the interval does not change.
    act(() => {
      useChartStore.getState().setInterval('1W');
    });
    expect(useChartStore.getState().interval).toBe('1D');

    await user.keyboard('{Shift>}{ArrowRight}{/Shift}');
    await waitFor(() => {
      expect(close()).toHaveTextContent('349.21');
    });
    expect(liveEngine().calls.at(-1)?.bars).toHaveLength(2);

    await user.click(screen.getByRole('button', { name: 'Exit replay' }));
    await waitFor(() => {
      expect(close()).toHaveTextContent('342.56');
    });
    expect(screen.getByRole('button', { name: '1 week' })).toBeEnabled();
  });
});
