import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { App } from '../App.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useThemeStore } from '../store/themeStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  AAPL_BARS,
  barsBody,
  HEALTH_OK,
  INDICATORS,
  QUOTES,
  renderWithQuery,
  stubApi,
  SYMBOLS,
} from '../test/render.tsx';
import { setAmountsHidden } from './formatNumber.ts';
import { opensPalette } from './keyTarget.ts';

vi.mock('../chart/ChartEngine.ts', () => import('../test/fakeChartEngine.ts'));

beforeEach(() => {
  useChartStore.setState(useChartStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
  window.history.replaceState(null, '', '#/chart'); // a test before may have left another page
  useReplayStore.setState(useReplayStore.getInitialState());
  useThemeStore.setState({ theme: 'dark' });
  useIndicatorStore.setState({ instances: [], seq: 0 });
  useSettingsStore.setState(useSettingsStore.getInitialState());
  stubApi({
    '/api/health': { body: HEALTH_OK },
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
    '/api/indicators': { body: INDICATORS },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

async function runFromPalette(user: ReturnType<typeof userEvent.setup>, query: string) {
  await user.keyboard('{Control>}k{/Control}');
  const palette = screen.getByRole('dialog', { name: 'Command palette' });
  await user.keyboard(query);
  await within(palette).findAllByRole('option');
  await user.keyboard('{Enter}');
  expect(screen.queryByRole('dialog', { name: 'Command palette' })).not.toBeInTheDocument();
}

describe('CommandPalette', () => {
  it('runs a symbol, a scale toggle, a theme switch and an indicator from one search', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findByText('Apple Inc. · 1D · NASDAQ');

    await runFromPalette(user, 'gbpusd');
    expect(useChartStore.getState().symbol).toBe('GBPUSD=X');

    await runFromPalette(user, 'log');
    expect(useChartStore.getState().scaleMode).toBe('log');

    await runFromPalette(user, 'indexed to 100');
    expect(useChartStore.getState().scaleMode).toBe('indexed');

    await runFromPalette(user, 'chart type baseline');
    expect(useChartStore.getState().chartType).toBe('baseline');

    await runFromPalette(user, 'light');
    expect(useThemeStore.getState().theme).toBe('light');

    await runFromPalette(user, 'add ema');
    expect(useIndicatorStore.getState().instances.map((i) => i.id)).toEqual(['ema']);

    // Actions on an indicator that is on the chart.
    await runFromPalette(user, 'ema 9 remove');
    expect(useIndicatorStore.getState().instances).toEqual([]);
    expect(screen.getByText('Removed EMA 9')).toBeInTheDocument();
  });

  it('hides the log, % and indexed scales and refuses Compare on a spread at or below zero (LP7)', async () => {
    const spread = {
      ...SYMBOLS[1],
      symbol: 'SYN:AAPL-TSLA',
      display: 'AAPL-TSLA',
      name: 'Apple Inc. − Tesla, Inc.',
      type: 'synthetic',
      group: 'Synthetic',
      exchange: 'Pair',
      legs: ['AAPL', 'TSLA'],
    };
    const bars = AAPL_BARS.map((b, i) => ({ ...b, open: 5 - 5 * i, close: 4 - 5 * i }));
    stubApi({
      '/api/health': { body: HEALTH_OK },
      '/api/symbols': { body: [...SYMBOLS, spread] },
      '/api/quotes': { body: QUOTES },
      '/api/bars': { body: barsBody('SYN:AAPL-TSLA', '1D', bars) },
      '/api/indicators': { body: INDICATORS },
    });
    useChartStore.setState({ symbol: 'SYN:AAPL-TSLA', chartType: 'line', scaleMode: 'log' });
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await vi.waitFor(() => {
      expect(useUiStore.getState().scaleLock).toContain('at or below zero');
    });

    await user.keyboard('{Control>}k{/Control}');
    await user.keyboard('scale');
    const palette = screen.getByRole('dialog', { name: 'Command palette' });
    const labels = (await within(palette).findAllByRole('option')).map((o) => o.textContent);
    expect(labels.join(' ')).toContain('auto-fit price scale');
    expect(labels.join(' ')).not.toMatch(/logarithmic|percent scale|indexed to 100/);
    await user.keyboard('{Escape}');

    useUiStore.getState().openModal('compare');
    await user.type(await screen.findByRole('combobox', { name: 'Symbol' }), 'tsla{Enter}');
    expect(useChartStore.getState().compare).toEqual([]);
    expect(useUiStore.getState().toast?.message).toMatch(
      /^No compare: AAPL-TSLA has values at or below zero/,
    );
  });

  it('applies a template with Replace or Add (LP6)', async () => {
    const ema = { length: 50, source: 'close', offset: 0 };
    const template = {
      name: 'Swing setup',
      revision: 1,
      problems: [],
      items: [
        { id: 'ema', version: 1, params: ema, styles: {}, visible: true, pane_stretch: null },
      ],
    };
    stubApi({
      '/api/health': { body: HEALTH_OK },
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
      '/api/indicators': { body: INDICATORS },
      '/api/templates': { body: { templates: [template] } },
    });
    useIndicatorStore.setState({
      instances: [{ uid: 'sma-1', id: 'sma', params: {}, styles: {}, visible: true }],
      seq: 1,
    });
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findByText('Apple Inc. · 1D · NASDAQ');

    await runFromPalette(user, 'apply template swing setup (add)');
    const ids = () => useIndicatorStore.getState().instances.map((i) => i.id);
    // The first command that needs the chart waits for it to load (DH2).
    await waitFor(() => {
      expect(ids()).toEqual(['sma', 'ema']);
    });
    await runFromPalette(user, 'apply template swing setup (replace)');
    expect(ids()).toEqual(['ema']);
    expect(useIndicatorStore.getState().instances[0]?.params).toEqual(ema);
  });

  it('goes to the sectors and planner views', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findByText('Apple Inc. · 1D · NASDAQ');

    await runFromPalette(user, 'go to sectors');
    expect(useUiStore.getState().view).toBe('research');
    useUiStore.getState().setView('chart');
    await runFromPalette(user, 'go to planner');
    expect(useUiStore.getState().view).toBe('planner');
    // A chart command from another view goes to the chart first.
    await runFromPalette(user, 'add ema');
    expect(useUiStore.getState().view).toBe('chart');
  });

  it('opens a page in a window of its own, this one staying where it is (FL1)', async () => {
    const open = vi.fn();
    vi.stubGlobal('open', open);
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findByText('Apple Inc. · 1D · NASDAQ');
    act(() => {
      useUiStore.setState({ pageTabs: { agents: 'accounts' } }); // the tab Agents was left on
    });

    await runFromPalette(user, 'portfolio new window');
    await runFromPalette(user, 'open agents in a new window');
    expect(open.mock.calls).toEqual([
      ['/?window=page#/portfolio/holdings', '_blank', 'popup,noopener'],
      ['/?window=page#/agents/accounts', '_blank', 'popup,noopener'],
    ]);
    expect(useUiStore.getState().view).toBe('chart');

    // The same words without them still open the page here.
    await runFromPalette(user, 'open calendar');
    expect(useUiStore.getState().view).toBe('calendar');
    expect(open).toHaveBeenCalledTimes(2);
  });

  it('lists the last commands first when it opens, not an indicator’s own (FL1)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findByText('Apple Inc. · 1D · NASDAQ');
    await user.keyboard('{Control>}k{/Control}');
    // Nothing ran yet, and the new windows wait for a word.
    const groups = () => screen.getAllByRole('group').map((g) => g.getAttribute('aria-label'));
    expect(groups()).not.toContain('Recent');
    expect(groups()).not.toContain('New window');
    await user.keyboard('{Escape}');

    await runFromPalette(user, 'add ema');
    await runFromPalette(user, 'ema 9 remove');
    await runFromPalette(user, 'light');
    await user.keyboard('{Control>}k{/Control}');
    const recent = screen.getByRole('group', { name: 'Recent' });
    expect(
      within(recent)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['Switch to dark themeView', 'Add Exponential Moving AverageEMA']);
    // The first of the list, so Enter runs the last one again.
    expect(within(recent).getAllByRole('option')[0]).toBe(screen.getAllByRole('option')[0]);
    await user.keyboard('{Enter}');
    expect(useThemeStore.getState().theme).toBe('dark');
  });

  it('works out what is typed, says what it used, and Enter copies it (WV3)', async () => {
    const user = userEvent.setup();
    const writeText = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue();
    useSettingsStore.setState((s) => ({ privacy: { ...s.privacy, hide_amounts: true } }));
    setAmountsHidden(true); // nothing here is the user's amount
    renderWithQuery(<App />);
    await screen.findByText('Apple Inc. · 1D · NASDAQ');
    const symbol = useChartStore.getState().symbol;
    const type = async (text: string) => {
      await user.keyboard('{Control>}k{/Control}');
      await user.keyboard(text);
      return screen.getByRole('dialog', { name: 'Command palette' });
    };

    let palette = await type('23.56*100');
    expect(within(palette).getAllByRole('option')[0]).toHaveTextContent('= 2,356.00');
    await user.keyboard('{Enter}');
    expect(writeText).toHaveBeenLastCalledWith('2356');
    expect(useUiStore.getState().toast?.message).toBe('Copied 2356');
    expect(useUiStore.getState().recentCommands).toEqual([]);

    palette = await type('aapl*2 in ₪');
    const row = await within(palette).findByRole('option', { name: /^= ₪2,543\.17/ });
    expect(row).toHaveTextContent(
      'AAPL $342.56 on 20/11/2026 · ₪/$ 3.712 on 04/12/2026 (Bank of Israel)',
    );
    await user.keyboard('{Escape}');

    palette = await type('1/300');
    expect(within(palette).getAllByRole('option')[0]).toHaveTextContent('= 0.003333');
    await user.keyboard('{Escape}');

    palette = await type('tsla*2');
    expect(await within(palette).findByText(/^No price for TSLA/)).toBeInTheDocument();
    await user.keyboard('{Escape}');

    // A ticker alone is a symbol, and a finished text runs nothing on the chart.
    palette = await type('brk');
    expect(within(palette).queryByText(/^=/)).not.toBeInTheDocument();
    expect(useChartStore.getState().symbol).toBe(symbol);
    setAmountsHidden(false);
  });

  it('a saved pair’s own name is that symbol, a sum around it is not (WV3)', async () => {
    const ratio = {
      ...SYMBOLS[1],
      symbol: 'SYN:AAPL_TSLA',
      display: 'AAPL/TSLA',
      name: 'Apple Inc. ÷ Tesla, Inc.',
      type: 'synthetic',
      legs: ['AAPL', 'TSLA'],
    };
    stubApi({
      '/api/health': { body: HEALTH_OK },
      '/api/symbols': { body: [...SYMBOLS, ratio] },
      '/api/quotes': { body: QUOTES },
      '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
      '/api/indicators': { body: INDICATORS },
    });
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findByText('Apple Inc. · 1D · NASDAQ');
    await user.keyboard('{Control>}k{/Control}');
    const palette = screen.getByRole('dialog', { name: 'Command palette' });
    await user.keyboard('aapl/tsla');
    // The symbol, then its page (WV7).
    expect(await within(palette).findAllByRole('option', { name: /AAPL\/TSLA/ })).toHaveLength(2);
    expect(within(palette).queryByText(/^(=|No price|Reading)/)).toBeNull();
    await user.keyboard('*2');
    expect(await within(palette).findByText(/^No price for TSLA/)).toBeInTheDocument();
    await user.keyboard('{Escape}');
  });

  it('opens a symbol’s page, but not while a replay of it is on (WV7)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await screen.findByText('Apple Inc. · 1D · NASDAQ');
    act(() => {
      useReplayStore.setState({ mode: 'on', symbol: 'AAPL' });
    });
    for (const [symbol, view] of [
      ['aapl', 'chart'],
      ['tsla', 'symbol'],
    ]) {
      await user.keyboard(`{Control>}k{/Control}${symbol ?? ''} page`);
      await user.click(await screen.findByRole('option', { name: /· its page/ }));
      expect(useUiStore.getState().view).toBe(view);
    }
    expect(useUiStore.getState().pageTabs.symbol).toBe('TSLA');
    // A part of the page named alone is that part's own place, not every symbol's page.
    await user.keyboard('{Control>}k{/Control}notes');
    await screen.findAllByRole('option');
    expect(screen.queryByRole('option', { name: /· its page/ })).toBeNull();
    await user.keyboard('{Escape}');
  });

  it('hides the amounts of a note while they are hidden, and still finds it by them (WV9)', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/health': { body: HEALTH_OK },
      '/api/symbols': { body: SYMBOLS },
      '/api/symbol-notes': {
        body: { notes: [{ symbol: 'AAPL', note: 'Cost ₪66,700 for 120 shares', updated_at: '' }] },
      },
    });
    renderWithQuery(<App />);
    act(() => {
      setAmountsHidden(true);
    });
    await user.keyboard('{Control>}k{/Control}66,700');
    const found = await screen.findByRole('option', { name: /^AAPL: Cost/ });
    expect(found).not.toHaveTextContent(/66,700|120/);
    act(() => {
      setAmountsHidden(false);
    });
    await user.keyboard('{Escape}');
  });

  it('says when nothing matches and closes with Esc', async () => {
    const user = userEvent.setup();
    renderWithQuery(<App />);
    await user.keyboard('{Control>}k{/Control}');
    await user.keyboard('zzzz');
    const palette = screen.getByRole('dialog', { name: 'Command palette' });
    expect(within(palette).getByRole('status')).toHaveTextContent('Nothing matches “zzzz”');
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog', { name: 'Command palette' })).not.toBeInTheDocument();
  });

  it('opens with Ctrl+K or Cmd+K, also from a text field', () => {
    const key = (init: KeyboardEventInit) => opensPalette(new KeyboardEvent('keydown', init));
    expect(key({ code: 'KeyK', key: 'k', ctrlKey: true })).toBe(true);
    expect(key({ code: 'KeyK', key: 'K', metaKey: true })).toBe(true);
    expect(key({ code: 'KeyK', key: 'ל', ctrlKey: true })).toBe(true); // a Hebrew layout (WV9)
    expect(key({ code: 'KeyK', key: 'k' })).toBe(false);
    expect(key({ code: 'KeyK', key: 'k', ctrlKey: true, altKey: true })).toBe(false);
  });
});
