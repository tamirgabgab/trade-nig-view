import { act, renderHook } from '@testing-library/react';

import { useUiStore } from '../store/uiStore.ts';
import { useFadedView } from './useFadedView.ts';

afterEach(() => {
  Reflect.deleteProperty(document, 'startViewTransition');
  useUiStore.setState(useUiStore.getInitialState());
});

describe('useFadedView (UT2)', () => {
  it('follows the store at once without the View Transitions API', () => {
    const { result } = renderHook(useFadedView);
    act(() => {
      useUiStore.getState().setView('planner');
    });
    expect(result.current).toBe('planner');
  });

  it('changes the store at once, the rendering in the fade, ending on the newest view', () => {
    const pending: (() => void)[] = [];
    Object.defineProperty(document, 'startViewTransition', {
      configurable: true,
      value: (update: () => void) => {
        pending.push(update);
      },
    });
    const { result } = renderHook(useFadedView);
    act(() => {
      useUiStore.getState().setView('planner');
    });
    // The address and Back read the store: already there.
    expect(useUiStore.getState().view).toBe('planner');
    expect(result.current).toBe('chart');
    act(() => {
      useUiStore.getState().setView('agents');
    });
    act(() => {
      for (const update of pending) update();
    });
    expect(result.current).toBe('agents');
  });
});
