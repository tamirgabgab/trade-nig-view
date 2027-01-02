import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Gap } from '../api/analysis.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { GENERAL_DEFAULTS } from '../store/generalSettings.ts';
import { usePanelWidthStore } from '../store/panelWidthStore.ts';
import { useStructureStore } from '../store/structureStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { QUOTES, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { RightSidebar } from './RightSidebar.tsx';

/** Pretend the window is narrower than 1024 px (or not). Motion reduced: exits are instant. */
function stubWindow(narrow: boolean) {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({
      matches: query.includes('reduce') || narrow,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  );
}

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
  // Rows are found by their symbol's text; the rail as it comes.
  useSettingsStore.setState({ heatmap: 'off', general: GENERAL_DEFAULTS });
  useStructureStore.setState({ gaps: true, gapMinPct: 1, gapPartial: false });
  stubApi({ '/api/symbols': { body: SYMBOLS }, '/api/quotes': { body: QUOTES } });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const watchlist = () => screen.queryByRole('region', { name: 'Watchlist' });

describe('RightSidebar', () => {
  it('groups the pinned buttons: Market, Analysis, Strategy, Claude, Learn, then the pages (UT2)', () => {
    stubWindow(false);
    renderWithQuery(<RightSidebar />);
    const rail = screen.getByRole('toolbar', { name: 'Sidebar widgets' });
    const groups = within(rail).getAllByRole('group');
    // Data has no pinned button by default: no empty group.
    expect(groups.map((g) => g.getAttribute('aria-label'))).toEqual([
      'Market',
      'Analysis',
      'Strategy',
      'Claude',
      'Learn',
      'Pages',
    ]);
    const names = (group: HTMLElement) =>
      within(group)
        .getAllByRole('button')
        .map((b) => b.getAttribute('aria-label'));
    expect(names(groups[0] as HTMLElement)).toEqual([
      'Hide watchlist',
      'Show data window',
      'Show alerts',
    ]);
    expect(names(groups[1] as HTMLElement)).toEqual(['Show trade plan', 'Show news']);
    expect(names(groups[3] as HTMLElement)).toEqual(['Show claude chat']); // XY8
    expect(names(groups[5] as HTMLElement)).toEqual([
      'Open today',
      'Open portfolio',
      'Open calendar',
    ]);
    // The tooltip names the group; the button's name stays the action.
    const plan = screen.getByRole('button', { name: 'Show trade plan' });
    expect(within(plan).getByTestId('tooltip')).toHaveTextContent('Analysis · Show trade plan');
  });

  it('keeps the other buttons under More tabs, by group; one opens its tab (UT2)', async () => {
    stubWindow(false);
    const user = userEvent.setup();
    renderWithQuery(<RightSidebar />);
    const more = screen.getByRole('button', { name: 'More tabs' });
    await user.click(more);
    const menu = screen.getByRole('menu', { name: 'More tabs' });
    expect(
      within(menu)
        .getAllByRole('group')
        .map((g) => g.getAttribute('aria-label')),
    ).toEqual(['Market', 'Analysis', 'Data', 'Pages']);
    expect([...menu.querySelectorAll('[role^="menuitem"]')].map((i) => i.textContent)).toEqual([
      'Object tree',
      'Scan',
      'Desk',
      'Statistics',
      'Forecast',
      'Volatility',
      'Regime',
      'Risk',
      'Equity compare',
      'Phase plane',
      'Schematic',
      'Data quality',
      'Gaps',
      'Screener',
      'Watch board',
      'Wall',
      'Status',
    ]);
    await user.click(within(menu).getByRole('menuitemcheckbox', { name: 'Desk' }));
    expect(useUiStore.getState().sidebarTab).toBe('desk');
    // The open tab is under More: More says so.
    expect(more).toHaveAttribute('data-active');
    await user.click(more);
    expect(screen.getByRole('menuitemcheckbox', { name: 'Desk' })).toHaveAttribute(
      'aria-checked',
      'true',
    );
    await user.click(screen.getByRole('menuitem', { name: 'Screener' }));
    expect(useUiStore.getState().view).toBe('screener');
  });

  it('shows the names beside the icons, kept in Settings; none on a narrow window (UT2)', async () => {
    stubWindow(false);
    const user = userEvent.setup();
    const { unmount } = renderWithQuery(<RightSidebar />);
    const toggle = screen.getByRole('button', { name: 'Show names' });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    await user.click(toggle);
    expect(useSettingsStore.getState().general.rail.names).toBe(true);
    const rail = screen.getByRole('toolbar', { name: 'Sidebar widgets' });
    expect(rail).toHaveAttribute('data-names');
    expect(within(rail).getByRole('button', { name: 'Show alerts' })).toHaveTextContent('Alerts');
    expect(screen.getByRole('button', { name: 'Hide names' })).toHaveAttribute(
      'aria-expanded',
      'true',
    );
    unmount();
    stubWindow(true);
    renderWithQuery(<RightSidebar />);
    expect(screen.queryByRole('button', { name: /names$/ })).not.toBeInTheDocument();
    expect(screen.getByRole('toolbar', { name: 'Sidebar widgets' })).not.toHaveAttribute(
      'data-names',
    );
  });

  it('pins and unpins from a right-click on the rail (UT2)', async () => {
    stubWindow(false);
    const user = userEvent.setup();
    renderWithQuery(<RightSidebar />);
    const rail = screen.getByRole('toolbar', { name: 'Sidebar widgets' });
    fireEvent.contextMenu(within(rail).getByRole('button', { name: 'Show news' }));
    const menu = screen.getByRole('menu', { name: 'Rail buttons' });
    await user.click(within(menu).getByRole('menuitemcheckbox', { name: 'Gaps' }));
    await user.click(within(menu).getByRole('menuitemcheckbox', { name: 'News' }));
    // It stays open for several picks.
    expect(menu).toBeInTheDocument();
    expect(useSettingsStore.getState().general.rail.pinned).toContain('gaps');
    await user.keyboard('{Escape}');
    expect(within(rail).getByRole('group', { name: 'Data' })).toContainElement(
      screen.getByRole('button', { name: 'Show gaps' }),
    );
    expect(screen.queryByRole('button', { name: 'Show news' })).not.toBeInTheDocument();
  });

  it('docks the watchlist on a wide window; the button collapses and restores it', async () => {
    stubWindow(false);
    const user = userEvent.setup();
    renderWithQuery(<RightSidebar />);
    expect(watchlist()).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Hide watchlist' }));
    expect(watchlist()).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Show watchlist' }));
    expect(watchlist()).toBeInTheDocument();
  });

  it('floats it on a narrow window, closed by the button, Esc or a click outside', async () => {
    stubWindow(true);
    const user = userEvent.setup();
    renderWithQuery(
      <>
        <button type="button">Outside</button>
        <RightSidebar />
      </>,
    );
    expect(watchlist()).not.toBeInTheDocument();

    const toggle = screen.getByRole('button', { name: 'Show watchlist' });
    await user.click(toggle);
    expect(watchlist()).toBeInTheDocument();
    // An Esc that a dialog already handled leaves it open.
    const handled = new KeyboardEvent('keydown', { key: 'Escape', cancelable: true });
    handled.preventDefault();
    window.dispatchEvent(handled);
    expect(watchlist()).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(watchlist()).not.toBeInTheDocument();

    await user.click(toggle);
    await user.click(screen.getByText('SPX'));
    expect(watchlist()).toBeInTheDocument(); // clicks inside keep it open
    await user.click(screen.getByRole('button', { name: 'Outside' }));
    expect(watchlist()).not.toBeInTheDocument();
  });

  it('switches the panel between watchlist, data window and gaps', async () => {
    stubWindow(false);
    const user = userEvent.setup();
    const pivotsView = {
      instance: { uid: 'p1', id: 'pivots', params: {}, styles: {}, visible: true },
      spec: undefined,
      params: {},
      label: 'Pivots 1 1',
      error: null,
      isFetching: false,
      note: null,
      benchmarkNote: null,
      outputs: [
        {
          name: 'high',
          label: 'Pivot high',
          plot: 'markers' as const,
          style: { shape: 'circle', position: 'above' },
          color: '#f23645',
          lineWidth: 2,
          values: [null, 13],
          displayShift: 1,
          ahead: [],
          offset: 0,
          readable: true,
          lineStyle: undefined,
          shown: true,
        },
      ],
    };
    const gap: Gap = {
      time: '2026-11-18',
      filledTime: null,
      direction: 'up',
      kind: 'full',
      top: 12,
      bottom: 11,
      sizePct: 9.09,
      fillPrice: null,
    };
    useChartDataStore.getState().setData({
      bars: [
        { time: '2026-11-17', open: 10, high: 11, low: 9, close: 10.5, volume: 1000 },
        { time: '2026-11-18', open: 12.2, high: 13, low: 12, close: 12.5, volume: 2500 },
      ],
      decimals: 2,
      hasVolume: true,
      views: [pivotsView],
      gaps: [gap],
    });
    renderWithQuery(<RightSidebar />);

    await user.click(screen.getByRole('button', { name: 'Show data window' }));
    const data = screen.getByRole('region', { name: 'Data window' });
    // The tab's code loads with its first opening (OP1).
    await waitFor(() => {
      expect(data).toHaveTextContent('Wed 18 Nov 2026');
    });
    expect(data).toHaveTextContent('Close12.50');
    // The crosshair on the first bar shows that bar.
    act(() => {
      useChartDataStore.getState().setHoverIndex(0);
    });
    expect(data).toHaveTextContent('Close10.50');
    // The pivot of bar 1 (confirmed one bar later) shows on bar 0, where its dot is drawn.
    expect(within(data).getByRole('region', { name: 'Pivots 1 1' })).toHaveTextContent(
      'Pivot high13.00',
    );
    expect(watchlist()).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'More tabs' }));
    await user.click(screen.getByRole('menuitemcheckbox', { name: 'Gaps' }));
    const gaps = screen.getByRole('region', { name: 'Gaps' });
    await waitFor(() => {
      expect(gaps).toHaveTextContent('1 gap, 1 open');
    });
    await user.click(within(gaps).getByRole('button', { name: /9\.09%/ }));
    expect(useChartDataStore.getState().focus).toMatchObject({ time: '2026-11-18' });

    // Its item in More tabs closes it.
    await user.click(screen.getByRole('button', { name: 'More tabs' }));
    await user.click(screen.getByRole('menuitemcheckbox', { name: 'Gaps' }));
    expect(screen.queryByRole('region', { name: 'Gaps' })).not.toBeInTheDocument();
  });

  it('loads the Strategy tab with its first opening, not with the chart (V0-3)', async () => {
    stubWindow(false);
    renderWithQuery(<RightSidebar />);
    fireEvent.click(screen.getByRole('button', { name: 'Show strategy' }));
    expect(screen.getByRole('status')).toHaveTextContent('Loading…');
    expect(await screen.findByRole('radiogroup', { name: 'Trader profile' })).toBeInTheDocument();
  });
});

describe('the wide and split side panel (UT3)', () => {
  const belowTitle = () => document.getElementById('sidebar-below-title');

  it('Widen keeps each tab its own width; Narrow brings it back', async () => {
    stubWindow(false);
    usePanelWidthStore.setState(usePanelWidthStore.getInitialState(), true);
    const user = userEvent.setup();
    renderWithQuery(<RightSidebar />);
    await user.click(screen.getByRole('button', { name: 'Widen the panel' }));
    expect(usePanelWidthStore.getState().tabs).toEqual({ watchlist: 'wide' });
    expect(screen.getByRole('button', { name: 'Narrow the panel' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    // Another tab keeps the panel's width.
    act(() => {
      useUiStore.getState().showSidebar('data', false);
    });
    expect(screen.getByRole('button', { name: 'Widen the panel' })).toBeInTheDocument();
    act(() => {
      useUiStore.getState().showSidebar('watchlist', false);
    });
    await user.click(screen.getByRole('button', { name: 'Narrow the panel' }));
    expect(usePanelWidthStore.getState().tabs).toEqual({ watchlist: 320 });
  });

  it('Open below shows a second tab under the first, closed by its button or Esc', async () => {
    stubWindow(false);
    const user = userEvent.setup();
    renderWithQuery(<RightSidebar />);
    await user.click(screen.getByRole('button', { name: 'Open below' }));
    const menu = screen.getByRole('menu', { name: 'Open below' });
    // Every tab but the open one.
    expect(within(menu).queryByRole('menuitemcheckbox', { name: 'Watchlist' })).toBeNull();
    await user.click(within(menu).getByRole('menuitemcheckbox', { name: 'Data window' }));
    expect(belowTitle()).toHaveTextContent('Data window');
    expect(screen.getByRole('separator', { name: 'Resize the lower tab' })).toBeInTheDocument();
    // The rail shows both open.
    const rail = screen.getByRole('toolbar', { name: 'Sidebar widgets' });
    expect(within(rail).getByRole('button', { name: 'Hide data window' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    await user.click(screen.getByRole('button', { name: 'Close Data window' }));
    expect(belowTitle()).toBeNull();
    // Esc in the lower tab's content is the content's; on its header it closes the tab, the
    // focus back on Open below.
    act(() => {
      useUiStore.getState().setSidebarBelow('data');
    });
    const lower = screen.getByRole('region', { name: 'Data window' });
    const content = lower.querySelector('div[class*="scroll"] *');
    if (content === null) throw new Error('no content');
    fireEvent.keyDown(content, { key: 'Escape' });
    expect(belowTitle()).toHaveTextContent('Data window');
    fireEvent.keyDown(screen.getByRole('button', { name: 'Close Data window' }), {
      key: 'Escape',
    });
    expect(belowTitle()).toBeNull();
    expect(screen.getByRole('button', { name: 'Open below' })).toHaveFocus();
  });

  it('Shift+click on a rail button opens it below; a plain click on it closes it', async () => {
    stubWindow(false);
    const user = userEvent.setup();
    renderWithQuery(<RightSidebar />);
    const rail = screen.getByRole('toolbar', { name: 'Sidebar widgets' });
    await user.keyboard('{Shift>}');
    await user.click(within(rail).getByRole('button', { name: 'Show data window' }));
    await user.keyboard('{/Shift}');
    expect(useUiStore.getState()).toMatchObject({ sidebarTab: 'watchlist', sidebarBelow: 'data' });
    await user.click(within(rail).getByRole('button', { name: 'Hide data window' }));
    expect(useUiStore.getState().sidebarBelow).toBeNull();
    expect(watchlist()).toBeInTheDocument();
  });

  it('floating (narrow), no Widen, no Open below, no lower tab', () => {
    stubWindow(true);
    useUiStore.setState({
      sidebarBelow: 'data',
      watchlist: { docked: true, floating: true },
    });
    renderWithQuery(<RightSidebar />);
    expect(screen.queryByRole('button', { name: 'Widen the panel' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Open below' })).toBeNull();
    expect(belowTitle()).toBeNull();
  });
});

it('marks the panel wide from 600 px, for the two-column layouts (UT3)', () => {
  stubWindow(false);
  usePanelWidthStore.setState({
    ...usePanelWidthStore.getInitialState(),
    tabs: { watchlist: 599 },
  });
  renderWithQuery(<RightSidebar />);
  const panel = () => document.getElementById('side-panel');
  expect(panel()).not.toHaveAttribute('data-wide');
  act(() => {
    usePanelWidthStore.getState().setTabWidth('watchlist', 600);
  });
  expect(panel()).toHaveAttribute('data-wide');
});
