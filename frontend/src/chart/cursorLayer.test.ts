import { CursorLayer, type Cursor } from './cursorLayer.ts';

/** Bars 10 px apart, twenty of them. */
const layer = (cursors: readonly Cursor[], onMoved = vi.fn()) => {
  const made = new CursorLayer({
    indexToX: (index) => index * 10,
    barAt: (x) => Math.min(19, Math.max(0, Math.round(x / 10))),
    timeAt: (index) => index * 60,
    colors: () => ({ line: '#fff', background: '#000' }),
    font: () => 'sans-serif',
  });
  made.set(cursors, onMoved);
  return { made, onMoved };
};

const A = { name: 'A', index: 5, time: 300 } as const;
const B = { name: 'B', index: 12, time: 720 } as const;

describe('CursorLayer', () => {
  it('drags the nearest cursor from bar to bar, saying each bar once', () => {
    const { made, onMoved } = layer([A, B]);
    expect(made.grips({ x: 52, y: 0 })).toBe(true);
    expect(made.grips({ x: 80, y: 0 })).toBe(false);
    expect(made.grab({ x: 118, y: 40 })).toBe(true);
    made.move({ x: 119, y: 40 }); // within a click's slop
    expect(onMoved).not.toHaveBeenCalled();
    for (const x of [133, 134, 151]) made.move({ x, y: 40 });
    expect(onMoved.mock.calls).toEqual([
      ['B', 780],
      ['B', 900],
    ]);
    made.drop(true);
    made.move({ x: 60, y: 40 });
    expect(onMoved).toHaveBeenCalledTimes(2);
  });

  it('goes back to its bar when the drag is given up', () => {
    const { made, onMoved } = layer([A]);
    made.grab({ x: 50, y: 0 });
    made.move({ x: 90, y: 0 });
    // Ten older bars loaded meanwhile: its bar is another one now, its time is not.
    made.set([{ name: 'A', index: 19, time: 540 }]);
    made.drop(false);
    expect(onMoved.mock.calls.at(-1)).toEqual(['A', 300]);
  });

  it('stays on the time it was placed on when a press moves nothing', () => {
    const { made, onMoved } = layer([A]);
    made.grab({ x: 50, y: 0 });
    made.drop(false);
    expect(onMoved).not.toHaveBeenCalled();
  });

  it('draws the lines on every pane and the letters on the price pane alone', () => {
    const { made } = layer([A, B]);
    const context = { fillRect: vi.fn(), fillText: vi.fn() };
    const draw = (letters: boolean) => {
      const target = {
        useMediaCoordinateSpace: (run: (scope: unknown) => void) => {
          run({ context, mediaSize: { width: 200, height: 100 } });
        },
      };
      const view = made.pane(letters).paneViews?.()[0];
      view?.renderer()?.draw(target as never);
    };
    draw(false);
    expect(context.fillRect.mock.calls).toEqual([
      [50, 0, 1, 100],
      [120, 0, 1, 100],
    ]);
    expect(context.fillText).not.toHaveBeenCalled();
    draw(true);
    expect(context.fillText.mock.calls.map(([text]) => text as string)).toEqual(['A', 'B']);
  });
});
