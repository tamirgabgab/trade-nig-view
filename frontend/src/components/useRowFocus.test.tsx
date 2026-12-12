import { act, renderHook } from '@testing-library/react';

import { useUiStore } from '../store/uiStore.ts';
import { useRowFocus } from './useRowFocus.ts';

const journalId = (go: { place: string; id: string }) => (go.place === 'journal' ? go.id : null);

describe('useRowFocus', () => {
  beforeEach(() => {
    useUiStore.setState({ rowGo: null });
  });

  it('takes a matching click once and clears it, so a panel mounted later does not', () => {
    const taken: string[] = [];
    const { result, unmount } = renderHook(() =>
      useRowFocus(journalId, { onTake: (id) => taken.push(id) }),
    );
    act(() => {
      useUiStore.setState({ rowGo: { place: 'journal', id: 'd1', seq: 5 } });
    });
    expect(result.current).toBe('d1');
    expect(taken).toEqual(['d1']);
    expect(useUiStore.getState().rowGo).toBeNull();
    unmount();
    const later = renderHook(() => useRowFocus(journalId));
    expect(later.result.current).toBeNull();
  });

  it('leaves another place’s click for its own panel', () => {
    renderHook(() => useRowFocus(journalId));
    act(() => {
      useUiStore.setState({ rowGo: { place: 'calendar', id: '2026-11', seq: 6 } });
    });
    expect(useUiStore.getState().rowGo).not.toBeNull();
  });
});
