import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { Bar } from '../api/bars.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { stubApi } from '../test/render.tsx';
import { dayToTime, timeToDay } from './timeParam.ts';
import { anchorOf, startAnchorPick, useAnchorPick } from './useAnchorPick.ts';

const AVWAP = {
  id: 'avwap',
  version: 1,
  name: 'Anchored VWAP',
  short_name: 'AVWAP',
  category: 'volume',
  category_label: 'Volume',
  overlay: true,
  params: [
    { name: 'anchor', type: 'time', default: 0, label: 'Anchor', min: 0, max: 7258118400 },
    {
      name: 'source',
      type: 'source',
      default: 'hlc3',
      label: 'Source',
      options: ['close', 'hlc3'],
      option_labels: ['Close', 'HLC3'],
    },
  ],
  outputs: [{ name: 'vwap', label: 'AVWAP', plot: 'line', color: '#E91E63', style: {} }],
  levels: [],
  learn_slug: 'avwap',
  description: '',
};

const bar = (time: Bar['time']): Bar => ({ time, open: 1, high: 1, low: 1, close: 1, volume: 1 });
const BARS = [bar('2024-03-01'), bar('2024-03-04'), bar('2024-03-05')];

function fakeEngine(element: HTMLElement): ChartEngine {
  // Only what the pick uses: the chart's element and the bar under the pointer (bar 1).
  return { element: () => element, barIndexAtClientX: () => 1 } as unknown as ChartEngine;
}

function renderPick(bars: readonly Bar[] = BARS) {
  const element = document.createElement('div');
  document.body.append(element);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  renderHook(
    () => {
      useAnchorPick(true, bars, { current: fakeEngine(element) });
    },
    { wrapper },
  );
  return element;
}

beforeEach(() => {
  stubApi({ '/api/indicators': { body: [AVWAP] } });
  useIndicatorStore.setState(useIndicatorStore.getInitialState());
  useUiStore.setState({ anchorPick: null, toast: null });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('time params', () => {
  it('are a UTC day, 0 for none', () => {
    expect(dayToTime('2024-03-04')).toBe(1_709_510_400);
    expect(timeToDay(1_709_510_400 + 14 * 3600)).toBe('2024-03-04');
    expect(dayToTime('')).toBe(0);
    expect(timeToDay(0)).toBe('');
  });
});

describe('the Anchored VWAP pick', () => {
  it('adds an AVWAP anchored at the clicked daily bar, and says how the pick works', async () => {
    const element = renderPick();
    act(() => {
      startAnchorPick(null);
    });
    expect(useUiStore.getState().toast?.message).toMatch(/Esc cancels/);
    await waitFor(() => {
      fireEvent.pointerDown(element, { button: 0, clientX: 10 });
      expect(useIndicatorStore.getState().instances).toHaveLength(1);
    });
    expect(useIndicatorStore.getState().instances[0]).toMatchObject({
      id: 'avwap',
      params: { anchor: dayToTime('2024-03-04'), source: 'hlc3' },
    });
    expect(useUiStore.getState().anchorPick).toBeNull();
  });

  it('moves the AVWAP being edited to an intraday bar, to the second', () => {
    const uid = useIndicatorStore.getState().add('avwap', { anchor: 5, source: 'close' });
    const element = renderPick([bar(1_709_300_000), bar(1_709_303_600)]);
    act(() => {
      startAnchorPick(uid);
    });
    fireEvent.pointerDown(element, { button: 0, clientX: 10 });
    expect(useIndicatorStore.getState().instances).toEqual([
      expect.objectContaining({ uid, params: { anchor: 1_709_303_600, source: 'close' } }),
    ]);
  });

  it('keeps an intraday bar at 00:00 UTC that bar, not its whole day', () => {
    expect(anchorOf(1_704_758_400)).toBe(1_704_758_399);
    expect(anchorOf(1_704_758_400 + 3600)).toBe(1_704_758_400 + 3600);
    expect(anchorOf('2024-01-09')).toBe(1_704_758_400);
  });

  it('does not bring back an AVWAP removed while its pick waited', () => {
    const uid = useIndicatorStore.getState().add('avwap', { anchor: 5, source: 'close' });
    const element = renderPick();
    act(() => {
      startAnchorPick(uid);
    });
    useIndicatorStore.setState({ instances: [] });
    fireEvent.pointerDown(element, { button: 0, clientX: 10 });
    expect(useIndicatorStore.getState().instances).toEqual([]);
    expect(useUiStore.getState().anchorPick).toBeNull();
  });

  it('waits for a left click, and Esc cancels it', () => {
    const element = renderPick();
    act(() => {
      startAnchorPick(null);
    });
    fireEvent.pointerDown(element, { button: 2, clientX: 10 });
    expect(useUiStore.getState().anchorPick).not.toBeNull();
    act(() => {
      fireEvent.keyDown(window, { key: 'Escape' });
    });
    expect(useUiStore.getState().anchorPick).toBeNull();
    expect(useIndicatorStore.getState().instances).toEqual([]);
  });
});
