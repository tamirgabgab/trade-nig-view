import { act, render, screen } from '@testing-library/react';

import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Toast } from './Toast.tsx';

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

afterEach(() => {
  vi.useRealTimers();
});

const stay = (toastSeconds: 3 | 15 | null) => {
  const general = useSettingsStore.getState().general;
  useSettingsStore.setState({ general: { ...general, toastSeconds } });
};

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

  it('stays Settings › General’s time; one with Undo at least 5 s (DEF3)', () => {
    vi.useFakeTimers();
    stay(3);
    render(<Toast />);
    act(() => {
      useUiStore.getState().showToast('Saved');
    });
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    expect(useUiStore.getState().toast).toBeNull();
    act(() => {
      useUiStore.getState().showToast('Removed RSI', () => undefined);
    });
    act(() => {
      vi.advanceTimersByTime(4000);
    });
    expect(useUiStore.getState().toast).not.toBeNull();
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(useUiStore.getState().toast).toBeNull();
  });

  it('Until closed: no timer, a × button closes it (DEF3)', () => {
    vi.useFakeTimers();
    stay(null);
    render(<Toast />);
    act(() => {
      useUiStore.getState().showToast('Saved');
    });
    act(() => {
      vi.advanceTimersByTime(60_000);
    });
    expect(screen.getByRole('status')).toHaveTextContent('Saved');
    act(() => {
      screen.getByRole('button', { name: 'Close' }).click();
    });
    expect(useUiStore.getState().toast).toBeNull();
  });
});
