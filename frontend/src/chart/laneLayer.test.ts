import type { IPrimitivePaneRenderer } from 'lightweight-charts';

import {
  fitted,
  LANE_HEAD,
  LANE_ROW,
  LaneLayer,
  laneRuns,
  rowOf,
  runEdges,
  stepsInto,
  type LaneView,
} from './laneLayer.ts';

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
    // a bus's cells are its values
    expect(laneRuns(['10', '10', ' ', 'x1'], 4)).toEqual([
      { from: 0, to: 1, state: '10' },
      { from: 3, to: 3, state: 'x1' },
    ]);
  });

  it('steps between true and false only, not after a gap, from undecided or at the forming bar', () => {
    const steps = (states: string, forming = states.length) => {
      const runs = laneRuns(states, forming);
      return runs.filter((run, k) => stepsInto(run, runs[k - 1])).map((run) => run.from);
    };
    expect(steps('0110')).toEqual([1, 3]);
    expect(steps('01 10')).toEqual([1, 4]);
    expect(steps('--10-1')).toEqual([3]);
    expect(steps('0111', 3)).toEqual([1]);
  });

  it('cuts a value that has no room as waveform viewers do', () => {
    expect(fitted('1011', 4)).toBe('1011');
    expect(fitted('1011', 3)).toBe('10+');
    expect(fitted('1011', 1)).toBe('');
    expect(fitted('5', 1)).toBe('5');
    expect(fitted('5', 0)).toBe('');
  });

  it('covers its bars whole, and a pulse zoomed out is one pixel at least', () => {
    expect(runEdges({ from: 2, to: 4, state: '1' }, 100, 10)).toEqual([115, 145]);
    expect(runEdges({ from: 50, to: 50, state: '1' }, 100, 0.1)).toEqual([105, 106]);
  });

  const COLORS = {
    rule: '#0000ff',
    wave: '#00ff00',
    undecided: '#ff0000',
    text: '#ffffff',
    warning: '#ff8800',
    font: 'sans-serif',
  };

  /** What `view` draws on bars 10 px wide: its rectangles with their colours, its paths, its text. */
  function drawnOf(view: LaneView) {
    const rects: (number | string)[][] = [];
    const paths: string[] = [];
    const texts: (number | string)[][] = [];
    const context = {
      fillStyle: '',
      strokeStyle: '',
      lineWidth: 1,
      fillRect: (...rect: number[]) => rects.push([...rect, context.fillStyle]),
      measureText: () => ({ width: 6 }),
      fillText: (...text: [string, number, number]) => texts.push([...text, context.fillStyle]),
      beginPath: vi.fn(),
      moveTo: (x: number, y: number) => paths.push(`${String(x)},${String(y)}`),
      lineTo: vi.fn(),
      closePath: vi.fn(),
      fill: () => paths.push('fill'),
      stroke: () => paths.push(`stroke ${context.strokeStyle}`),
    };
    const layer = new LaneLayer(
      (i) => 5 + i * 10,
      () => COLORS,
    );
    layer.set(view);
    const draw = (paint: (scope: unknown) => void) => {
      paint({ context, mediaSize: { width: 100, height: 100 } });
    };
    layer
      .paneViews()[0]
      ?.renderer()
      ?.draw({ useMediaCoordinateSpace: draw } as unknown as Target);
    return { rects, paths, texts, layer };
  }

  const wave = (cells: LaneView['lanes'][number]['cells'], color: string | null = null) => ({
    cells,
    color,
    bus: typeof cells !== 'string',
  });
  /** The top and the bottom of a lane's waveform. */
  const high = (lane: number) => LANE_HEAD + rowOf(lane) * LANE_ROW + 3;
  const low = (lane: number) => high(lane) + LANE_ROW - 6;
  const ink = (hex: string, alpha = 1) =>
    `rgba(${[1, 3, 5].map((k) => String(parseInt(hex.slice(k, k + 2), 16))).join(', ')}, ${String(alpha)})`;

  it('draws a lane as a line that steps up and down, the rule’s in the accent, a user’s colour first', () => {
    const { rects } = drawnOf({
      lanes: [wave('11'), wave('01'), wave('0-', '#123456')],
      style: 'wave',
      marks: [],
      forming: 2,
      rows: 4,
    });
    expect(rects).toEqual([
      [0, high(0), 20, 2, ink('#0000ff')],
      [0, low(1) - 1.5, 10, 1.5, ink('#00ff00')],
      [10, high(1), 10, 1.5, ink('#00ff00')],
      [10, high(1), 1.5, LANE_ROW - 6, ink('#00ff00')], // the step up
      [0, low(2) - 1.5, 10, 1.5, ink('#123456')],
      [10, high(2) + 5.5, 10, 1, ink('#ff0000')], // undecided: a red band and its middle line
      [10, high(2), 10, LANE_ROW - 6, ink('#ff0000', 0.22)],
    ]);
  });

  it('draws filled blocks on a baseline when Settings says so, and the forming bar faint', () => {
    const { rects } = drawnOf({
      lanes: [wave('01')],
      style: 'filled',
      marks: [],
      forming: 1,
      rows: 2,
    });
    expect(rects).toEqual([
      [0, low(0) - 2, 10, 2, ink('#0000ff')],
      [10, high(0), 10, LANE_ROW - 6, ink('#0000ff', 0.85 * 0.4)],
    ]);
  });

  it('draws a bus’s value in its cell where it fits, red where it is undecided', () => {
    const { rects, paths, texts } = drawnOf({
      lanes: [wave('111'), wave(['10', '10', 'x1'])],
      style: 'wave',
      marks: [],
      forming: 3,
      rows: 3,
    });
    expect(rects).toHaveLength(1); // the rule's line only
    const middle = high(1) + (LANE_ROW - 6) / 2;
    expect(paths).toEqual([
      `0,${String(middle)}`,
      `stroke ${ink('#00ff00')}`,
      `20,${String(middle)}`,
      `stroke ${ink('#ff0000')}`,
    ]);
    expect(texts).toEqual([['10', 10, middle, ink('#ffffff')]]); // 'x1' has no room in 10 px
  });

  it('draws a machine’s states by name, a stay a cell, and one entered again as two (LK15)', () => {
    const { texts, paths } = drawnOf({
      lanes: [
        {
          cells: '--00111122'.split(''),
          bus: true,
          color: null,
          // "Exit" has an x and is known
          states: { names: ['Idle', 'Exit', 'A'], again: new Set([6]) },
        },
      ],
      style: 'wave',
      marks: [],
      forming: 10,
      rows: 2,
    });
    const middle = high(0) + (LANE_ROW - 6) / 2;
    // 20 px a cell: two letters of 6 px each at the most (the stub's text is 6 px in all)
    expect(texts.map(([name, x]) => [name, x])).toEqual([
      ['x', 10],
      ['Idle', 30],
      ['Exit', 50],
      ['Exit', 70], // entered again on its third bar
      ['A', 90],
    ]);
    expect(paths.filter((p) => p.startsWith('stroke'))).toEqual([
      `stroke ${ink('#ff0000')}`,
      ...Array<string>(4).fill(`stroke ${ink('#0000ff')}`),
    ]);
    expect(paths[0]).toBe(`0,${String(middle)}`);
  });

  it('draws the marks under the rule’s lane, a firing over the rest', () => {
    const { paths, layer } = drawnOf({
      lanes: [wave('11')],
      style: 'wave',
      marks: [
        { at: 1, kind: 'fired' },
        { at: 0, kind: 'would' },
      ],
      forming: 2,
      rows: 3,
    });
    expect(layer.height).toBe(LANE_HEAD + 3 * LANE_ROW);
    // The hollow one first, then the full one; both between the rule's lane and the next.
    const y = String(LANE_HEAD + 1.5 * LANE_ROW - 4.5);
    expect(paths).toEqual([`5,${y}`, 'stroke #ffffff', `15,${y}`, 'fill', 'stroke #ffffff']);
    layer.set(null);
    expect(layer.height).toBe(0);
  });
});
