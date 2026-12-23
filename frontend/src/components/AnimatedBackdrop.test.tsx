import { act } from '@testing-library/react';

import { useSettingsStore } from '../store/settingsStore.ts';
import { useThemeStore } from '../store/themeStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { AnimatedBackdrop } from './AnimatedBackdrop.tsx';

/** A 2D context that keeps every fill colour it is given (jsdom has no canvas). */
function recordingContext(fills: string[]) {
  const ctx: Record<string, unknown> = {};
  const noop = () => undefined;
  for (const name of ['setTransform', 'clearRect', 'fillRect', 'strokeRect', 'beginPath']) {
    ctx[name] = noop;
  }
  for (const name of ['moveTo', 'lineTo', 'stroke', 'fill', 'fillText', 'arc']) ctx[name] = noop;
  return new Proxy(ctx, {
    set(target, key, value: unknown) {
      if (key === 'fillStyle' && typeof value === 'string') fills.push(value);
      target[key as string] = value;
      return true;
    },
  });
}

describe('AnimatedBackdrop', () => {
  const fills: string[] = [];

  beforeEach(() => {
    fills.length = 0;
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(
      recordingContext(fills) as unknown as CanvasRenderingContext2D,
    );
    useSettingsStore.setState({ ...useSettingsStore.getInitialState(), motion: 'reduced' });
    useThemeStore.setState({ theme: 'amber', follow: false });
  });

  afterEach(() => {
    vi.restoreAllMocks();
    document.documentElement.style.removeProperty('--color-chart-up');
  });

  it("repaints the drifting candles in Terminal mode's colours when it turns on (ER6)", () => {
    renderWithQuery(<AnimatedBackdrop kind="candles" />);
    expect(fills.some((f) => f.startsWith('rgba(255, 192, 77'))).toBe(false);
    // tokens.css gives the candles Terminal mode's amber under data-terminal.
    document.documentElement.style.setProperty('--color-chart-up', '#ffc04d');
    act(() => {
      useSettingsStore.setState({ terminalMode: true });
    });
    expect(fills.some((f) => f.startsWith('rgba(255, 192, 77'))).toBe(true);
  });
});
