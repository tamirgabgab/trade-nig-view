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
    // No tab yet: the page's first.
    expect(formatRoute({ view: 'agents', tab: null, profile: 'day' })).toBe(
      '#/agents/recommendations/day',
    );
  });

  it('reads an address back, Research as an alias of Sectors', () => {
    expect(parseRoute('#/agents/accounts/long_term')).toEqual({
      view: 'agents',
      tab: 'accounts',
      profile: 'long_term',
    });
    expect(parseRoute('#/research/map')).toEqual({ view: 'research', tab: 'map', profile: null });
    expect(parseRoute('#/sectors/nothing')).toEqual({ view: 'research', tab: null, profile: null });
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
    await popTo('#/planner/withdraw', { key: 1, depth: 0 });
    expect(useUiStore.getState()).toMatchObject({
      view: 'planner',
      pageTabs: { planner: 'withdraw' },
    });
    await popTo('#/planner/nowhere', { key: 2, depth: 0 });
    expect(window.location.hash).toBe('#/planner/withdraw');
  });

  it('closes an overlay on Back, and takes its entry back when it closes by itself', async () => {
    window.history.replaceState(null, '', '#/chart');
    stop = startRouter();
    const close = vi.fn();
    const push = vi.spyOn(window.history, 'pushState');
    openOverlay(close);
    expect(push).toHaveBeenCalledWith(expect.objectContaining({ depth: 1 }), '', '#/chart');
    // Back to the place under it: the overlay closes, the view stays.
    await popTo('#/chart', { key: 0, depth: 0 });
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
});
