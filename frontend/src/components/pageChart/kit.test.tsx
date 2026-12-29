import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import { LineChart } from '../../research/LineChart.tsx';
import { useUiStore } from '../../store/uiStore.ts';
import { legendOf, pngFileName, standalone } from './chartPng.ts';

const DAYS = ['2026-01-02', '2026-01-05', '2026-01-06', '2026-01-07', '2026-01-08'];
/** The chart's width in jsdom (`useChartWidth`'s default) and its right gutter. */
const WIDTH = 640;
const RIGHT_EDGE = WIDTH - 44;

function chart(time = DAYS) {
  const view = render(
    <LineChart
      time={time}
      lines={[
        { name: 'AAPL', values: time.map((_, i) => 100 + i) },
        { name: 'SPY', values: time.map((_, i) => 100 + 2 * i) },
      ]}
      label="Relative strength"
      title="Relative strength"
      readout={(i) => `Day ${String(i)}`}
    />,
  );
  const svg = screen.getByRole('img', { name: 'Relative strength' }) as unknown as SVGSVGElement;
  // The SVG drawn at its own size: a client x is its px.
  svg.getBoundingClientRect = () => ({ left: 0, width: WIDTH }) as DOMRect;
  // jsdom's SVG elements have no pointer capture.
  svg.setPointerCapture = () => undefined;
  svg.releasePointerCapture = () => undefined;
  return { ...view, svg };
}

const readout = () => document.querySelector('[class*="readout"]')?.textContent;
const reset = () => screen.queryByRole('button', { name: 'Reset zoom: Relative strength' });
/** The dates under the plot: the first and the last day shown. */
const dates = (svg: SVGSVGElement) =>
  [...svg.querySelectorAll('text')].map((t) => t.textContent).filter((t) => t.includes('/'));

describe('the page chart kit (UT6)', () => {
  it('reads the day under the pointer on its line, and the last day without one', () => {
    const { svg } = chart();
    expect(readout()).toBe('Day 4');
    fireEvent.pointerMove(svg, { clientX: 0 });
    expect(readout()).toBe('Day 0');
    expect(svg.querySelectorAll('[data-png="skip"]').length).toBeGreaterThan(0);
    fireEvent.pointerLeave(svg);
    expect(readout()).toBe('Day 4');
  });

  it('zooms to a dragged range, fits it, and Reset shows the whole again', () => {
    const { svg } = chart();
    expect(dates(svg)).toEqual(['02/01/2026', '08/01/2026']);
    fireEvent.pointerDown(svg, { clientX: 400, pointerId: 1, button: 0 });
    fireEvent.pointerMove(svg, { clientX: RIGHT_EDGE, pointerId: 1 });
    expect(svg.querySelector('rect[data-png="skip"]')).not.toBeNull();
    fireEvent.pointerUp(svg, { clientX: RIGHT_EDGE, pointerId: 1 });
    expect(dates(svg)[1]).toBe('08/01/2026');
    expect(dates(svg)[0]).not.toBe('02/01/2026');
    fireEvent.click(reset() as HTMLElement);
    expect(reset()).toBeNull();
    expect(dates(svg)).toEqual(['02/01/2026', '08/01/2026']);
  });

  it('takes a short drag for a click, not a zoom', () => {
    const { svg } = chart();
    fireEvent.pointerDown(svg, { clientX: 400, pointerId: 1, button: 0 });
    fireEvent.pointerMove(svg, { clientX: 403, pointerId: 1 });
    fireEvent.pointerUp(svg, { clientX: 403, pointerId: 1 });
    expect(reset()).toBeNull();
  });

  it('zooms with the wheel only while Ctrl (or ⌘) is held: a plain wheel scrolls the page', () => {
    const { svg } = chart();
    expect(fireEvent.wheel(svg, { deltaY: -100, clientX: 400 })).toBe(true);
    expect(reset()).toBeNull();
    expect(fireEvent.wheel(svg, { deltaY: -100, clientX: 400, ctrlKey: true })).toBe(false);
    expect(reset()).not.toBeNull();
    fireEvent.wheel(svg, { deltaY: 100, clientX: 400, metaKey: true });
    fireEvent.wheel(svg, { deltaY: 100, clientX: 400, metaKey: true });
    expect(reset()).toBeNull();
  });

  it('stops at the narrowest window instead of jumping back to the whole', () => {
    const { svg } = chart();
    for (let i = 0; i < 60; i += 1)
      fireEvent.wheel(svg, { deltaY: -100, clientX: 400, ctrlKey: true });
    expect(reset()).not.toBeNull();
  });

  it('drops a drag the browser cancels', () => {
    const { svg } = chart();
    fireEvent.pointerDown(svg, { clientX: 300, pointerId: 1, button: 0 });
    fireEvent.pointerMove(svg, { clientX: 500, pointerId: 1 });
    fireEvent.pointerCancel(svg, { pointerId: 1 });
    expect(svg.querySelector('rect[data-png="skip"]')).toBeNull();
    fireEvent.pointerUp(svg, { clientX: 500, pointerId: 1 });
    expect(reset()).toBeNull();
  });

  it('shows the whole of a re-run over the same days', () => {
    const { svg, rerender } = chart();
    fireEvent.wheel(svg, { deltaY: -100, clientX: 400, ctrlKey: true });
    rerender(
      <LineChart
        time={DAYS}
        lines={[{ name: 'AAPL', values: [100, 99, 98, 97, 96] }]}
        label="Relative strength"
        title="Relative strength"
        readout={(i) => `Day ${String(i)}`}
      />,
    );
    expect(reset()).toBeNull();
  });

  it('shows the whole of new data', () => {
    const { svg, rerender } = chart();
    fireEvent.wheel(svg, { deltaY: -100, clientX: 400, ctrlKey: true });
    expect(reset()).not.toBeNull();
    rerender(
      <LineChart
        time={DAYS.slice(1)}
        lines={[{ name: 'AAPL', values: [1, 2, 3, 4] }]}
        label="Relative strength"
        title="Relative strength"
        readout={(i) => `Day ${String(i)}`}
      />,
    );
    expect(reset()).toBeNull();
  });

  it('says so when the browser cannot draw the PNG', async () => {
    // jsdom loads no image: one that fails, as a browser's does when it cannot draw the SVG.
    vi.stubGlobal(
      'Image',
      class {
        onerror: (() => void) | null = null;
        set src(_url: string) {
          queueMicrotask(() => this.onerror?.());
        }
      },
    );
    chart();
    fireEvent.click(screen.getByRole('button', { name: 'Download PNG: Relative strength' }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Could not save the chart as a PNG');
    });
    vi.unstubAllGlobals();
  });

  it("builds the PNG's legend from the series, and its SVG without the pointer's marks", () => {
    const { svg } = chart();
    expect(legendOf(svg).map((k) => k.name)).toEqual(['AAPL', 'SPY']);
    // An area with an edge of the page's colour is named by its fill (DH5).
    const area = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    area.innerHTML =
      '<path data-series="Cash" data-filled style="fill: rgb(1, 2, 3); stroke: rgb(9, 9, 9)" />';
    document.body.append(area);
    expect(legendOf(area)).toMatchObject([{ name: 'Cash', colour: 'rgb(1, 2, 3)' }]);
    area.remove();
    fireEvent.pointerMove(svg, { clientX: 300 });
    const copy = standalone(svg);
    expect(copy.querySelector('[data-png="skip"]')).toBeNull();
    expect(copy.getAttribute('xmlns')).toBe('http://www.w3.org/2000/svg');
    expect(copy.querySelectorAll('path[data-series]')).toHaveLength(2);
    // The halo of a name stays behind its letters.
    const name = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    name.style.setProperty('paint-order', 'stroke');
    svg.append(name);
    const named = standalone(svg).lastElementChild;
    expect(named?.getAttribute('paint-order')).toBe('stroke');
    // An inline style would win over it, with a theme's variable that is not in the image (MX3b).
    expect((named as SVGElement).style.getPropertyValue('paint-order')).toBe('');
    // The page's SVG keeps its own.
    expect(svg.querySelector('[data-png="skip"]')).not.toBeNull();
  });

  it("names the file after the chart's title and the day", () => {
    expect(pngFileName('Rolling Sharpe (63 sessions)', new Date('2026-12-19T10:00:00Z'))).toBe(
      'Rolling_Sharpe_63_sessions_2026-12-19.png',
    );
    expect(pngFileName('ρ', new Date('2026-12-19T10:00:00Z'))).toBe('chart_2026-12-19.png');
  });
});
