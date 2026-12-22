import type { IPrimitivePaneRenderer } from 'lightweight-charts';

import { LANE_HEAD, LANE_ROW, LaneLayer, laneRuns, rowOf, runEdges } from './laneLayer.ts';

type Target = Parameters<IPrimitivePaneRenderer['draw']>[0];

describe('the Logic analyzer’s lanes (LK9)', () => {
  it('cuts a lane into runs, none where the rule has no bar, and splits the forming bar', () => {
    expect(laneRuns('--0111 1', 8)).toEqual([
      { from: 0, to: 1, state: '-' },
      { from: 2, to: 2, state: '0' },
      { from: 3, to: 5, state: '1' },
      { from: 7, to: 7, state: '1' },
    ]);
    expect(laneRuns('0111', 3).slice(1)).toEqual([
      { from: 1, to: 2, state: '1' },
      { from: 3, to: 3, state: '1' },
    ]);
    expect(laneRuns('', 0)).toEqual([]);
  });

  it('covers its bars whole, and a pulse zoomed out is one pixel at least', () => {
    expect(runEdges({ from: 2, to: 4, state: '1' }, 100, 10)).toEqual([115, 145]);
    expect(runEdges({ from: 50, to: 50, state: '1' }, 100, 0.1)).toEqual([105, 106]);
  });

  it('draws each lane on its row, the marks under the rule’s, a firing over the rest', () => {
    const rects: number[][] = [];
    const drawn: string[] = [];
    const context = {
      fillStyle: '',
      strokeStyle: '',
      lineWidth: 1,
      fillRect: (...rect: number[]) => rects.push([...rect]),
      setLineDash: vi.fn(),
      beginPath: vi.fn(),
      moveTo: (x: number, y: number) => drawn.push(`${String(x)},${String(y)}`),
      lineTo: vi.fn(),
      closePath: vi.fn(),
      fill: () => drawn.push('fill'),
      stroke: () => drawn.push('stroke'),
    };
    const layer = new LaneLayer(
      (i) => 5 + i * 10,
      () => ({ accent: '#0000ff', muted: '#888888', text: '#ffffff', warning: '#ff8800' }),
    );
    layer.set({
      lanes: ['11', '01'],
      marks: [
        { at: 1, kind: 'fired' },
        { at: 0, kind: 'would' },
      ],
      forming: 2,
      rows: 3,
    });
    expect(layer.height).toBe(LANE_HEAD + 3 * LANE_ROW);
    const view = layer.paneViews()[0];
    const draw = (paint: (scope: unknown) => void) => {
      paint({ context, mediaSize: { width: 100, height: 100 } });
    };
    view?.renderer()?.draw({ useMediaCoordinateSpace: draw } as unknown as Target);
    const row = (lane: number) => LANE_HEAD + rowOf(lane) * LANE_ROW;
    expect(rects).toEqual([
      [0, row(0) + 3, 20, LANE_ROW - 6], // true, on both bars
      [0, row(1) + LANE_ROW - 4, 10, 1], // false: the baseline
      [10, row(1) + 3, 10, LANE_ROW - 6],
    ]);
    // The hollow one first, then the full one; both between the rule's lane and the next.
    const y = LANE_HEAD + 1.5 * LANE_ROW - 4.5;
    expect(drawn).toEqual([`5,${String(y)}`, 'stroke', `15,${String(y)}`, 'fill', 'stroke']);
    layer.set(null);
    expect(layer.height).toBe(0);
  });
});
