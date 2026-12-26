import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { localToday } from './components/lessonsView.ts';
import { formatRoute, openOverlay, parseRoute, startRouter } from './routes.ts';
import { useProfileStore } from './store/profileStore.ts';
import { useUiStore } from './store/uiStore.ts';

const popTo = async (hash: string, state: unknown) => {
  window.history.replaceState(state, '', hash);
  window.dispatchEvent(new PopStateEvent('popstate', { state }));
  await Promise.resolve();
};

describe('the address (UX9)', () => {
  it('names the view, the tab and, in Agents, the profile', () => {
    expect(formatRoute({ view: 'chart', tab: null, profile: 'swing' })).toBe('#/chart');
    expect(formatRoute({ view: 'research', tab: 'strength', profile: null })).toBe(
      '#/sectors/relative-strength',
    );
    expect(formatRoute({ view: 'planner', tab: 'home', profile: null })).toBe(
      '#/planner/apartment',
    );
    expect(formatRoute({ view: 'agents', tab: 'accounts', profile: 'long_term' })).toBe(
      '#/agents/accounts/long_term',
    );
    // The paper agents do not follow the shared profile.
    expect(formatRoute({ view: 'agents', tab: 'paper', profile: 'day' })).toBe(
      '#/agents/paper-agents',
    );
    expect(formatRoute({ view: 'portfolio', tab: 'income', profile: null })).toBe(
      '#/portfolio/income-tax',
    );
    // No tab yet: the page's first.
    expect(formatRoute({ view: 'agents', tab: null, profile: 'day' })).toBe('#/agents/home');
  });

  it('has the day of a day’s page in it (WV6), and only a real one', () => {
    const day = { view: 'day', tab: '2026-11-19', profile: null } as const;
    expect(formatRoute(day)).toBe('#/day/2026-11-19');
    expect(parseRoute('#/day/2026-11-19')).toEqual(day);
    for (const wrong of ['2026-02-30', '2026-13-45', 'yesterday', '2026-11-19x', ''])
      expect(parseRoute(`#/day/${wrong}`)).toEqual({ ...day, tab: null });
  });

  it('has the symbol of a symbol’s page in it (WV7), whatever its letters', () => {
    for (const tab of ['AAPL', '^GSPC', 'BRK/B', 'EURILS=X', 'SYN:AAPL_TSLA', 'a%b'])
      expect(parseRoute(formatRoute({ view: 'symbol', tab, profile: null }))).toEqual({
        view: 'symbol',
        tab,
        profile: null,
      });
    expect(formatRoute({ view: 'symbol', tab: 'BRK/B', profile: null })).toBe('#/symbol/BRK%2FB');
    // With no symbol, or a broken one, the page shows the chart's.
    for (const none of ['#/symbol', '#/symbol/', '#/symbol/%E0%A4%A'])
      expect(parseRoute(none)).toEqual({ view: 'symbol', tab: null, profile: null });
  });

  it('reads an address back, Research as an alias of Sectors', () => {
    expect(parseRoute('#/agents/accounts/long_term')).toEqual({
      view: 'agents',
      tab: 'accounts',
      profile: 'long_term',
    });
    expect(parseRoute('#/research/map')).toEqual({ view: 'research', tab: 'map', profile: null });
    expect(parseRoute('#/portfolio/net-worth')?.tab).toBe('worth');
    expect(parseRoute('#/sectors/nothing')).toEqual({ view: 'research', tab: null, profile: null });
    // Tabs that moved (BT5): their old addresses still lead to them.
    const moved = (hash: string) => {
      const at = parseRoute(hash);
      return at === null ? null : `${at.view}/${String(at.tab)}`;
    };
    expect(moved('#/agents/stages')).toBe('agents/home');
    expect(moved('#/sectors/agent')).toBe('agents/research');
    expect(moved('#/research/agent')).toBe('agents/research');
    expect(moved('#/agents/research-agent')).toBe('agents/research');
    expect(parseRoute('#/nowhere')).toBeNull();
    expect(parseRoute('')).toBeNull();
  });
});

describe('the router (UX9)', () => {
  let stop: () => void;
  beforeEach(() => {
    useUiStore.setState({ view: 'chart', pageTabs: {}, modal: null });
    useProfileStore.setState({ profile: 'position' });
  });
  afterEach(() => {
    stop();
    vi.restoreAllMocks();
  });

  it('opens on the place the address names, over the kept state', () => {
    window.history.replaceState(null, '', '#/agents/reviews/day');
    stop = startRouter();
    expect(useUiStore.getState()).toMatchObject({
      view: 'agents',
      pageTabs: { agents: 'reviews' },
    });
    expect(useProfileStore.getState().profile).toBe('day');
  });

  it('writes the place: a view or a tab pushes, a profile replaces', () => {
    window.history.replaceState(null, '', '#');
    stop = startRouter();
    expect(window.location.hash).toBe('#/chart');
    const push = vi.spyOn(window.history, 'pushState');
    const replace = vi.spyOn(window.history, 'replaceState');
    useUiStore.getState().openPage('agents', 'accounts');
    expect(window.location.hash).toBe('#/agents/accounts/position');
    expect(push).toHaveBeenCalledTimes(1);
    useProfileStore.getState().setProfile('swing');
    expect(window.location.hash).toBe('#/agents/accounts/swing');
    expect(push).toHaveBeenCalledTimes(1);
    expect(replace).toHaveBeenCalledTimes(1);
    useUiStore.getState().setPageTab('agents', 'reviews');
    expect(push).toHaveBeenCalledTimes(2);
  });

  it('shows the place Back goes to, and makes an unknown address its own', async () => {
    window.history.replaceState(null, '', '#/chart');
    stop = startRouter();
    await popTo('#/planner/withdraw', { key: 1, open: [] });
    expect(useUiStore.getState()).toMatchObject({
      view: 'planner',
      pageTabs: { planner: 'withdraw' },
    });
    await popTo('#/planner/nowhere', { key: 2, open: [] });
    expect(window.location.hash).toBe('#/planner/withdraw');
  });

  it('gives each day an entry of its own, so Back goes to the one before (WV6)', async () => {
    stop = startRouter();
    const push = vi.spyOn(window.history, 'pushState');
    useUiStore.getState().openPage('day', '2026-11-19');
    useUiStore.getState().openPage('day', '2026-11-18');
    expect(push.mock.calls.map((c) => c[2])).toEqual(['#/day/2026-11-19', '#/day/2026-11-18']);
    await popTo('#/day/2026-11-19', null);
    expect(useUiStore.getState()).toMatchObject({
      view: 'day',
      pageTabs: { day: '2026-11-19' },
    });
  });

  it('opens today for a day’s address with none or an impossible one, not the last seen (WV9)', async () => {
    stop = startRouter();
    for (const hash of ['#/day', '#/day/2026-02-30']) {
      useUiStore.getState().openPage('day', '2026-11-19');
      await popTo(hash, null);
      expect(window.location.hash).toBe(`#/day/${localToday()}`);
    }
  });

  it('names the chart’s symbol in a symbol’s address with none, so Back returns to it (WV7)', async () => {
    window.history.replaceState(null, '', '#/symbol');
    stop = startRouter(() => 'AAPL');
    expect(window.location.hash).toBe('#/symbol/AAPL');
    useUiStore.getState().openPage('symbol', 'MSFT');
    await popTo('#/symbol/AAPL', null);
    expect(useUiStore.getState().pageTabs.symbol).toBe('AAPL');
    // Typed with none after a visit to another: the chart's again, not the last visited.
    useUiStore.getState().openPage('symbol', 'MSFT');
    await popTo('#/symbol', null);
    expect(window.location.hash).toBe('#/symbol/AAPL');
  });

  it('closes an overlay on Back, and takes its entry back when it closes by itself', async () => {
    window.history.replaceState(null, '', '#/chart');
    stop = startRouter();
    const close = vi.fn();
    const push = vi.spyOn(window.history, 'pushState');
    openOverlay(close);
    expect(push).toHaveBeenCalledWith(
      expect.objectContaining({ open: [expect.any(Number)] }),
      '',
      '#/chart',
    );
    // Back to the place under it: the overlay closes, the view stays.
    await popTo('#/chart', { key: 0, open: [] });
    expect(close).toHaveBeenCalledTimes(1);
    expect(useUiStore.getState().view).toBe('chart');

    const back = vi.spyOn(window.history, 'back').mockImplementation(() => undefined);
    const release = openOverlay(vi.fn());
    release();
    expect(back).toHaveBeenCalledTimes(1);
    // A move while the Back is on its way waits for it.
    useUiStore.getState().setView('markets');
    expect(window.location.hash).toBe('#/chart');
    window.dispatchEvent(new PopStateEvent('popstate', { state: null }));
    expect(window.location.hash).toBe('#/markets');
  });

  it('closes on one Back an overlay over a place pushed while another was still closing', async () => {
    window.history.replaceState(null, '', '#/chart');
    stop = startRouter();
    // The palette moves to the planner, then closes (its overlay goes with its exit).
    const palette = vi.fn();
    const releasePalette = openOverlay(palette);
    useUiStore.getState().setView('planner');
    const placed: unknown = window.history.state;
    vi.spyOn(window.history, 'back').mockImplementation(() => undefined);
    releasePalette();
    const settings = vi.fn();
    openOverlay(settings);
    await popTo('#/planner/market', placed);
    expect(settings).toHaveBeenCalledTimes(1);
    expect(palette).not.toHaveBeenCalled();
  });

  it('keeps a profile picked under an overlay when Back closes it', async () => {
    window.history.replaceState(null, '', '#/agents/accounts/position');
    stop = startRouter();
    const under: unknown = window.history.state;
    openOverlay(vi.fn());
    useProfileStore.getState().setProfile('swing');
    await popTo('#/agents/accounts/position', under);
    expect(useProfileStore.getState().profile).toBe('swing');
    expect(window.location.hash).toBe('#/agents/accounts/swing');
  });

  it('shows an address typed over an overlay, and closes it', async () => {
    window.history.replaceState(null, '', '#/chart');
    stop = startRouter();
    // As the palette's: its place in the store changes with it.
    const close = vi.fn(() => {
      useUiStore.setState({});
    });
    openOverlay(close);
    await popTo('#/agents/accounts/position', null);
    expect(close).toHaveBeenCalledTimes(1);
    expect(useUiStore.getState().view).toBe('agents');
    expect(window.location.hash).toBe('#/agents/accounts/position');
    // From then on it is an entry like the others: Back to it keeps what was picked over it.
    const under: unknown = window.history.state;
    openOverlay(vi.fn());
    useProfileStore.getState().setProfile('swing');
    await popTo('#/agents/accounts/position', under);
    expect(window.location.hash).toBe('#/agents/accounts/swing');
  });

  it('starts a reload on a fresh place, not on the overlay it left', () => {
    window.history.replaceState({ key: 1, open: [1] }, '', '#/chart');
    stop = startRouter();
    expect(window.history.state).toMatchObject({ open: [] });
  });
});
