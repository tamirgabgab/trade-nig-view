import { act, render, screen } from '@testing-library/react';

import { useUiStore } from '../store/uiStore.ts';
import { Toast } from './Toast.tsx';

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
});

describe('Toast', () => {
  it('says when a toast is on screen, once (U-1)', () => {
    const shown = vi.fn();
    render(<Toast />);
    expect(shown).not.toHaveBeenCalled();
    act(() => {
      useUiStore.getState().showToast('Position account: 1 fill', undefined, shown);
    });
    expect(screen.getByRole('status')).toHaveTextContent('Position account: 1 fill');
    expect(shown).toHaveBeenCalledTimes(1);
  });

  it('waits for a hidden tab to be seen before it counts as shown', () => {
    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true);
    const shown = vi.fn();
    render(<Toast />);
    act(() => {
      useUiStore.getState().showToast('Position account: 1 fill', undefined, shown);
    });
    expect(shown).not.toHaveBeenCalled();
    hidden.mockReturnValue(false);
    act(() => {
      document.dispatchEvent(new Event('visibilitychange'));
    });
    expect(shown).toHaveBeenCalledTimes(1);
    hidden.mockRestore();
  });
});
