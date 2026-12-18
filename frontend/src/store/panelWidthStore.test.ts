import { renderHook } from '@testing-library/react';

import {
  PANEL_WIDTHS,
  sanitizePersisted,
  usePanelWidthStore,
  useSidePanelWidth,
  useTabWidth,
} from './panelWidthStore.ts';
import { useUiStore } from './uiStore.ts';

afterEach(() => {
  usePanelWidthStore.setState(usePanelWidthStore.getInitialState(), true);
  useUiStore.setState(useUiStore.getInitialState());
});

describe('the side panel width of each tab (UT3)', () => {
  it('Strategy starts wide, the others at the width the panel was dragged to', () => {
    usePanelWidthStore.getState().setWidth('sidebar', 400);
    expect(renderHook(() => useTabWidth('strategy')).result.current).toBe('wide');
    expect(renderHook(() => useTabWidth('desk')).result.current).toBe(400);
  });

  it("each tab keeps its own width; null takes it back to the tab's default", () => {
    const { setTabWidth } = usePanelWidthStore.getState();
    setTabWidth('desk', 'wide');
    setTabWidth('strategy', 5000);
    expect(usePanelWidthStore.getState().tabs).toEqual({
      desk: 'wide',
      strategy: PANEL_WIDTHS.sidebar.max,
    });
    setTabWidth('strategy', null);
    expect(renderHook(() => useTabWidth('strategy')).result.current).toBe('wide');
  });

  it('wide is half the window, in px', () => {
    useUiStore.setState({ sidebarTab: 'strategy' });
    expect(renderHook(() => useSidePanelWidth()).result.current).toBe(
      Math.round(window.innerWidth / 2),
    );
  });

  it('keeps only known tabs and finite widths from storage', () => {
    const got = sanitizePersisted({
      tabs: { desk: 300, risk: 'wide', nope: 1, news: 'x', gaps: NaN },
    });
    expect(got.tabs).toEqual({ desk: 300, risk: 'wide' });
    expect(sanitizePersisted(null)).toMatchObject({ tabs: {}, below: 320 });
  });
});

describe('where a tab width does not apply (UT3 review)', () => {
  const media = (small: boolean) => {
    vi.stubGlobal(
      'matchMedia',
      vi.fn((query: string) => ({
        matches: small && query === '(max-width: 1099px)',
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    );
  };
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('under 1100 px every tab shows the one panel width, so the edge drags what is shown', () => {
    media(true);
    usePanelWidthStore.getState().setWidth('sidebar', 300);
    usePanelWidthStore.getState().setTabWidth('desk', 700);
    useUiStore.setState({ sidebarTab: 'desk' });
    expect(renderHook(() => useSidePanelWidth()).result.current).toBe(300);
  });

  it('beside a learn page on the chart a wide tab takes the panel width', () => {
    media(false);
    usePanelWidthStore.getState().setWidth('sidebar', 330);
    useUiStore.setState({ sidebarTab: 'strategy', view: 'chart', learnFor: 'rsi' });
    expect(renderHook(() => useSidePanelWidth()).result.current).toBe(330);
  });
});
