import { showsTab, useUiStore } from './uiStore.ts';

afterEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
});

describe('recent commands (FL1)', () => {
  it('keeps the last five, newest first, each once', () => {
    const { noteCommand } = useUiStore.getState();
    for (const id of ['a', 'b', 'c', 'd', 'e', 'f', 'c']) noteCommand(id);
    expect(useUiStore.getState().recentCommands).toEqual(['c', 'f', 'e', 'd', 'b']);
  });

  it('reads back only commands, whatever was stored', () => {
    const merge = useUiStore.persist.getOptions().merge;
    if (merge === undefined) throw new Error('no merge');
    const read = (recentCommands: unknown) =>
      merge({ recentCommands }, useUiStore.getInitialState()).recentCommands;
    expect(read(['a', 7, 'b', 'c', 'd', 'e', 'f'])).toEqual(['a', 'b', 'c', 'd', 'e']);
    expect(read('a')).toEqual([]);
  });
});

test('an alert on a drawing forgets the symbol a list opened the dialog on (FL1)', () => {
  useUiStore.getState().openModal('alert', 'NVDA');
  useUiStore.getState().openDrawingAlert('d1');
  expect(useUiStore.getState()).toMatchObject({ alertDrawing: 'd1', symbolSeed: '' });
});

describe('forgetIndicator', () => {
  it('closes the panels and drops the focus of a removed indicator only', () => {
    useUiStore.setState({
      settingsFor: 'rsi-1',
      learnFor: null,
      legendFocus: 'ema-2',
      emphasis: 'rsi-1',
    });
    useUiStore.getState().forgetIndicator('rsi-1');
    expect(useUiStore.getState()).toMatchObject({
      settingsFor: null,
      legendFocus: 'ema-2',
      emphasis: null,
    });
  });

  it('forgets every indicator without a uid (remove all)', () => {
    useUiStore.setState({ learnFor: 'ema-2', legendFocus: 'ema-2' });
    useUiStore.getState().forgetIndicator();
    expect(useUiStore.getState()).toMatchObject({ learnFor: null, legendFocus: null });
  });

  it('counts every navigation, so the same link scrolls again', () => {
    useUiStore.getState().openLearn('page:sma#why-it-works');
    useUiStore.getState().openLearn('page:sma#why-it-works');
    expect(useUiStore.getState()).toMatchObject({ learnFor: 'page:sma#why-it-works', learnNav: 2 });
  });

  it('keeps a learn page opened from the index when every indicator goes', () => {
    useUiStore.setState({ learnFor: 'page:combinations', legendFocus: 'ema-2' });
    useUiStore.getState().forgetIndicator();
    expect(useUiStore.getState()).toMatchObject({
      learnFor: 'page:combinations',
      legendFocus: null,
    });
  });
});

describe('the view', () => {
  it('closes a learn page when the other view is opened: it is read where it was opened', () => {
    const { openLearn, setView } = useUiStore.getState();
    openLearn('page:rsi');
    expect(useUiStore.getState().learnFor).toBe('page:rsi');
    setView('planner');
    expect(useUiStore.getState()).toMatchObject({ view: 'planner', learnFor: null });
    openLearn('page:xirr');
    setView('chart');
    expect(useUiStore.getState().learnFor).toBeNull();
  });
});

describe('intents', () => {
  it('numbers each one anew, so one cleared after use cannot look taken (UX7)', () => {
    const { openAgents } = useUiStore.getState();
    openAgents({ tab: 'recommendations', model: 'One' });
    const first = useUiStore.getState().agentsGo?.seq ?? 0;
    useUiStore.setState({ agentsGo: null });
    openAgents({ tab: 'recommendations', model: 'Two' });
    expect(useUiStore.getState().agentsGo?.seq).toBeGreaterThan(first);
  });
});

describe('the split side panel (UT3)', () => {
  const ui = () => useUiStore.getState();

  it('Shift puts a tab under the open one, and takes it away again', () => {
    ui().showSidebar('desk', false, true);
    expect(ui()).toMatchObject({ sidebarTab: 'watchlist', sidebarBelow: 'desk' });
    // Shift on the open tab does nothing; on another, it replaces the lower one.
    ui().showSidebar('watchlist', false, true);
    ui().showSidebar('risk', false, true);
    expect(ui()).toMatchObject({ sidebarTab: 'watchlist', sidebarBelow: 'risk' });
    ui().showSidebar('risk', false, true);
    expect(ui().sidebarBelow).toBeNull();
  });

  it("a plain click on the lower tab's button takes it away, on another tab changes the top", () => {
    ui().setSidebarBelow('desk');
    ui().showSidebar('desk', false);
    expect(ui()).toMatchObject({ sidebarTab: 'watchlist', sidebarBelow: null });
    ui().setSidebarBelow('desk');
    ui().showSidebar('alerts', false);
    expect(ui()).toMatchObject({ sidebarTab: 'alerts', sidebarBelow: 'desk' });
  });

  it('never shows one tab twice, and opening the lower one leaves it where it is', () => {
    ui().setSidebarBelow('watchlist');
    expect(ui().sidebarBelow).toBeNull();
    ui().setSidebarBelow('news');
    ui().openSidebar('news');
    expect(ui()).toMatchObject({ sidebarTab: 'watchlist', sidebarBelow: 'news' });
    // With the panel closed, the lower tab opens as the top one.
    useUiStore.setState({ watchlist: { docked: false, floating: false } });
    ui().openSidebar('news');
    expect(ui()).toMatchObject({ sidebarTab: 'news', sidebarBelow: null });
  });

  it('floating (narrow), Shift is a plain click and the lower tab stays', () => {
    ui().setSidebarBelow('desk');
    ui().showSidebar('risk', true, true);
    expect(ui()).toMatchObject({ sidebarTab: 'risk', sidebarBelow: 'desk' });
    expect(ui().watchlist.floating).toBe(true);
  });

  it('a stored lower tab survives a reload only when it is known and not the top', () => {
    const merge = useUiStore.persist.getOptions().merge;
    if (merge === undefined) throw new Error('no merge');
    const read = (p: unknown) => merge(p, useUiStore.getInitialState());
    expect(read({ sidebarTab: 'risk', sidebarBelow: 'desk' }).sidebarBelow).toBe('desk');
    expect(read({ sidebarTab: 'risk', sidebarBelow: 'risk' }).sidebarBelow).toBeNull();
    expect(read({ sidebarTab: 'risk', sidebarBelow: 'nope' }).sidebarBelow).toBeNull();
  });
});

describe('showsTab (UT3)', () => {
  it('counts the lower tab of a docked panel, and nothing while the panel is closed', () => {
    const s = (over: object) => ({ ...useUiStore.getState(), ...over });
    expect(showsTab(s({ sidebarTab: 'news' }), 'news')).toBe(true);
    expect(showsTab(s({ sidebarBelow: 'news' }), 'news')).toBe(true);
    expect(showsTab(s({ sidebarTab: 'risk' }), 'news')).toBe(false);
    const closed = { docked: false, floating: false };
    expect(showsTab(s({ sidebarTab: 'news', watchlist: closed }), 'news')).toBe(false);
  });
});
