import { act, renderHook, waitFor } from '@testing-library/react';

import { jsonResponse, stubApi } from '../test/render.tsx';
import { caretAfter, useExpressionDraft } from './useExpressionDraft.ts';

const remove = { do: 'remove', block: 1 } as const;

describe('useExpressionDraft (LK13)', () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('keeps the text until the drawing is whole, and undoes both as one', async () => {
    let answer: object = { text: '_truth and b', draft: ['close > 1'], whole: false, block: 0 };
    stubApi({ '/api/schematic/edit': () => jsonResponse(answer) });
    const { result } = renderHook(() => useExpressionDraft('a and b'));
    await act(() => result.current.edit(remove)); // the text is not checked yet
    expect(result.current.undo).toBeNull();
    act(() => {
      result.current.accept('a and b');
    });
    await act(() => result.current.edit(remove));
    expect(result.current).toMatchObject({
      text: 'a and b',
      drawn: '_truth and b',
      loose: ['close > 1'],
      unfinished: true,
    });
    answer = { text: 'close > 1 and b', draft: [], whole: true, block: 1 };
    await act(() => result.current.edit(remove));
    expect(result.current).toMatchObject({ text: 'close > 1 and b', unfinished: false });
    act(() => result.current.undo?.());
    expect(result.current).toMatchObject({ text: 'a and b', drawn: '_truth and b' });
    act(() => result.current.undo?.());
    expect(result.current).toMatchObject({ text: 'a and b', drawn: 'a and b', loose: [] });
    expect(result.current.undo).toBeNull();
    act(() => result.current.redo?.());
    expect(result.current.loose).toEqual(['close > 1']);
  });

  it('takes a burst of typing as one step, an inserted name as its own', () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => useExpressionDraft('a'));
    const type = (text: string, whole = false) => {
      act(() => {
        result.current.type(text, whole);
      });
    };
    type('ab');
    type('abc');
    vi.advanceTimersByTime(1500);
    type('abcd');
    type('abcd sma(', true);
    const back: string[] = [];
    while (result.current.undo !== null) {
      act(() => result.current.undo?.());
      back.push(result.current.text);
    }
    expect(back).toEqual(['abcd', 'abc', 'a']);
    type('b'); // what was undone is gone
    expect(result.current.redo).toBeNull();
  });

  it('takes nothing else while a change is on its way, and says why one is refused', async () => {
    stubApi({
      '/api/schematic/edit': { body: { text: 'x', draft: [], whole: true, block: 0 } },
    });
    const { result } = renderHook(() => useExpressionDraft(''));
    expect(result.current).toMatchObject({ drawn: '_truth', ahead: false });
    let waiting: Promise<unknown> = Promise.resolve();
    act(() => {
      waiting = result.current.edit(remove);
    });
    expect(result.current.busy).toBe(true);
    act(() => {
      result.current.type('close');
    });
    await act(() => waiting);
    expect(result.current).toMatchObject({ text: 'x', busy: false });
    act(() => {
      result.current.type('close');
    });
    stubApi({
      '/api/schematic/edit': { status: 422, body: { title: 'No', detail: 'It has no such pin' } },
    });
    act(() => {
      result.current.accept('close');
    });
    await act(() => result.current.edit(remove));
    await waitFor(() => {
      expect(result.current.error).toContain('It has no such pin');
    });
  });

  it('keeps the caret where it is in what did not change', () => {
    const [from, to] = ['rsi(14) < 30 and close > open', 'rsi(7) < 30 and close > open'];
    expect(caretAfter(3, from, to)).toBe(3);
    expect(caretAfter(from.indexOf('close'), from, to)).toBe(to.indexOf('close'));
    expect(caretAfter(from.length, from, to)).toBe(to.length);
    expect(caretAfter(6, from, 'rsi(')).toBe(4);
  });
});
