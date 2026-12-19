import { act, fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { Bar } from '../api/bars.ts';
import type { LogicalRange } from '../chart/seriesData.ts';
import { ChartNavigator } from './ChartNavigator.tsx';

const DAYS: Bar[] = Array.from({ length: 101 }, (_, i) => {
  const day = new Date(Date.UTC(2026, 0, 1 + i)).toISOString().slice(0, 10);
  return { time: day, open: 1, high: 2, low: 0.5, close: 1 + i, volume: 10 };
});

/** A chart engine's range as the navigator sees it: the range and its listeners. */
function fakeEngine(start: LogicalRange) {
  let range: LogicalRange | null = start;
  const listeners = new Set<(r: LogicalRange | null) => void>();
  const engine = {
    visibleLogicalRange: () => range,
    onVisibleRangeChange: (listener: (r: LogicalRange | null) => void) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    setVisibleRange: vi.fn((r: LogicalRange) => {
      range = r;
      for (const l of listeners) l(r);
    }),
    scrollToLatest: vi.fn(),
  };
  return engine;
}

/** The strip is 1000 px wide from x = 0 in these tests: a bar is 10 px. */
function strip() {
  const el = screen.getByTestId('chart-navigator');
  el.getBoundingClientRect = () => ({ left: 0, width: 1000 }) as DOMRect;
  el.setPointerCapture = () => undefined;
  return el;
}

describe('the navigator under the chart (UT8)', () => {
  it("draws the box over the chart's window and follows the chart's zoom and scroll", () => {
    const engine = fakeEngine({ from: 50, to: 100 });
    render(<ChartNavigator engine={engine} bars={DAYS} timeZone="UTC" />);
    const box = screen.getByRole('slider', { name: 'Visible bars' });
    expect(box.style.left).toBe('50%');
    expect(box.style.width).toBe('50%');
    expect(box).toHaveAttribute('aria-valuetext', '20/02/2026 to 11/04/2026');
    act(() => {
      engine.setVisibleRange({ from: 0, to: 25 });
    });
    expect(box.style.left).toBe('0%');
    expect(box.style.width).toBe('25%');
  });

  it('moves the chart by a drag of the box, zooms by an edge, jumps by a click beside it', () => {
    const engine = fakeEngine({ from: 50, to: 100 });
    const { container } = render(<ChartNavigator engine={engine} bars={DAYS} timeZone="UTC" />);
    const el = strip();
    fireEvent.pointerDown(el, { button: 0, clientX: 700, pointerId: 1 });
    fireEvent.pointerMove(el, { clientX: 500, pointerId: 1 });
    expect(engine.setVisibleRange).toHaveBeenLastCalledWith({ from: 30, to: 80 });
    fireEvent.pointerUp(el, { pointerId: 1 });
    // The left edge's handle zooms out, the right edge kept.
    const from = container.querySelector('[data-edge="from"]');
    if (from === null) throw new Error('no left handle');
    fireEvent.pointerDown(from, { button: 0, clientX: 300, pointerId: 2 });
    fireEvent.pointerMove(el, { clientX: 100, pointerId: 2 });
    expect(engine.setVisibleRange).toHaveBeenLastCalledWith({ from: 10, to: 80 });
    fireEvent.pointerUp(el, { pointerId: 2 });
    // A click beside the box centres the window there, its width kept.
    fireEvent.pointerDown(el, { button: 0, clientX: 950, pointerId: 3 });
    expect(engine.setVisibleRange).toHaveBeenLastCalledWith({ from: 60, to: 130 });
  });

  it('carries a drag on from the shifted window when older bars load under it', () => {
    const engine = fakeEngine({ from: 10, to: 60 });
    const { rerender } = render(<ChartNavigator engine={engine} bars={DAYS} timeZone="UTC" />);
    const el = strip();
    fireEvent.pointerDown(el, { button: 0, clientX: 300, pointerId: 1 });
    fireEvent.pointerMove(el, { clientX: 200, pointerId: 1 });
    // 100 older bars arrive before the chart has shifted its range: the window is now 100 later.
    const older: Bar[] = DAYS.slice(0, 100).map((b) => ({
      ...b,
      time: `2025-${String(b.time).slice(5)}`,
    }));
    rerender(<ChartNavigator engine={engine} bars={[...older, ...DAYS]} timeZone="UTC" />);
    engine.setVisibleRange.mockClear();
    // The first move re-anchors (a bar is now 5 px); the next moves from the shifted window.
    fireEvent.pointerMove(el, { clientX: 400, pointerId: 1 });
    expect(engine.setVisibleRange).not.toHaveBeenCalled();
    fireEvent.pointerMove(el, { clientX: 350, pointerId: 1 });
    expect(engine.setVisibleRange).toHaveBeenLastCalledWith({ from: 90, to: 140 });
  });

  it('moves by the keys, Home to the first bar and End to the latest', () => {
    const engine = fakeEngine({ from: 40, to: 80 });
    render(<ChartNavigator engine={engine} bars={DAYS} timeZone="UTC" />);
    const box = screen.getByRole('slider', { name: 'Visible bars' });
    fireEvent.keyDown(box, { key: 'ArrowRight' });
    expect(engine.setVisibleRange).toHaveBeenLastCalledWith({ from: 50, to: 90 });
    fireEvent.keyDown(box, { key: 'Home' });
    expect(engine.setVisibleRange).toHaveBeenLastCalledWith({ from: 0, to: 40 });
    fireEvent.keyDown(box, { key: 'End' });
    expect(engine.scrollToLatest).toHaveBeenCalled();
  });

  it('leaves a key with a modifier to its own shortcut (Shift+→ steps a replay)', () => {
    const engine = fakeEngine({ from: 40, to: 80 });
    render(<ChartNavigator engine={engine} bars={DAYS} timeZone="UTC" />);
    const box = screen.getByRole('slider', { name: 'Visible bars' });
    expect(fireEvent.keyDown(box, { key: 'ArrowRight', shiftKey: true })).toBe(true);
    expect(engine.setVisibleRange).not.toHaveBeenCalled();
  });

  it("ends with the bars it is given: a replay's stop at its cursor", () => {
    const engine = fakeEngine({ from: 0, to: 20 });
    const { rerender } = render(
      <ChartNavigator engine={engine} bars={DAYS.slice(0, 41)} timeZone="UTC" />,
    );
    const box = screen.getByRole('slider', { name: 'Visible bars' });
    expect(box.style.width).toBe('50%'); // 20 of the 40 bar steps shown
    rerender(<ChartNavigator engine={engine} bars={DAYS.slice(0, 81)} timeZone="UTC" />);
    expect(box.style.width).toBe('25%');
  });

  it('draws nothing without an engine or with fewer than two bars', () => {
    const { container, rerender } = render(
      <ChartNavigator engine={null} bars={DAYS} timeZone="UTC" />,
    );
    expect(container).toBeEmptyDOMElement();
    rerender(
      <ChartNavigator
        engine={fakeEngine({ from: 0, to: 1 })}
        bars={DAYS.slice(0, 1)}
        timeZone="UTC"
      />,
    );
    expect(container).toBeEmptyDOMElement();
  });
});
