import { newDrawing } from '../drawings/manager.ts';
import { useDrawingStore } from './drawingStore.ts';

const line = newDrawing(
  'trend_line',
  [
    { time: 1, price: 10 },
    { time: 2, price: 11 },
  ],
  'a',
);

beforeEach(() => {
  useDrawingStore.setState(useDrawingStore.getInitialState(), true);
  useDrawingStore.getState().load('AAPL', 1, [line]);
});

describe('drawingStore', () => {
  it('restores a removed drawing on its own symbol only', () => {
    const removed = useDrawingStore.getState().remove('a');
    expect(removed).toMatchObject({ index: 0, symbol: 'AAPL' });
    if (removed === null) return;

    useDrawingStore.getState().load('MSFT', 1, []);
    useDrawingStore.getState().restore(removed);
    expect(useDrawingStore.getState().drawings).toEqual([]);

    useDrawingStore.getState().load('AAPL', 2, []);
    useDrawingStore.getState().restore(removed);
    expect(useDrawingStore.getState().drawings).toEqual([line]);
  });

  it('unloads the symbol, and hiding all drops the selection', () => {
    useDrawingStore.getState().select('a');
    useDrawingStore.getState().toggle('hideAll');
    expect(useDrawingStore.getState().selectedId).toBeNull();

    useDrawingStore.getState().unload();
    expect(useDrawingStore.getState()).toMatchObject({ symbol: null, drawings: [] });
  });

  it('keeps a drawing made while the next symbol loads, to be saved', () => {
    useDrawingStore.getState().unload();
    const other = { ...line, id: 'b' };
    useDrawingStore.getState().add(other);
    useDrawingStore.getState().load('MSFT', 3, [line]);
    const s = useDrawingStore.getState();
    expect(s.drawings.map((d) => d.id)).toEqual(['a', 'b']);
    expect(s.edits).toBe(1);
  });

  it('removes all drawings and puts them back on the same symbol only', () => {
    const removed = useDrawingStore.getState().removeAll();
    expect(useDrawingStore.getState().drawings).toEqual([]);
    useDrawingStore.getState().load('MSFT', 1, []);
    useDrawingStore.getState().restoreAll(removed);
    expect(useDrawingStore.getState().drawings).toEqual([]);
    // A drawing made meanwhile stays; the removed ones come back before it.
    const other = { ...line, id: 'b' };
    useDrawingStore.getState().load('AAPL', 2, [other]);
    useDrawingStore.getState().restoreAll(removed);
    expect(useDrawingStore.getState().drawings).toEqual([line, other]);
  });
});
