import { useUiStore } from './uiStore.ts';

afterEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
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
