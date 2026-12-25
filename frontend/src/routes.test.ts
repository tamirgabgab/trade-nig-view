import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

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

  it('starts a reload on a fresh place, not on the overlay it left', () => {
    window.history.replaceState({ key: 1, open: [1] }, '', '#/chart');
    stop = startRouter();
    expect(window.history.state).toMatchObject({ open: [] });
  });
});
