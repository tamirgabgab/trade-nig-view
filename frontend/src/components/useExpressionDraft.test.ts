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

  it('gives a block its next value after the one on its way, and no step to the same again', async () => {
    const asked: object[] = [];
    stubApi({
      '/api/schematic/edit': (_url, init) => {
        const { text, edit } = JSON.parse(init?.body as string) as {
          text: string;
          edit: { pin: number; text: string };
        };
        asked.push(edit);
        const args = text.slice(5, -1).split(', ');
        args[edit.pin] = edit.text;
        return jsonResponse({ text: `macd(${args.join(', ')})`, draft: [], whole: true, block: 1 });
      },
    });
    const { result } = renderHook(() => useExpressionDraft('macd(12, 26, 9)'));
    act(() => {
      result.current.accept('macd(12, 26, 9)');
    });
    const give = (pin: number, text: string) => ({ do: 'give', block: 1, pin, text }) as const;
    let settled: string | null = null;
    await act(async () => {
      const [first, second] = [
        result.current.edit(give(0, '10')),
        result.current.edit(give(1, '30')),
      ];
      expect(await result.current.edit({ do: 'remove', block: 0 })).toBeNull(); // another block
      settled = await result.current.settled();
      await Promise.all([first, second]);
    });
    expect(settled).toBe('macd(10, 30, 9)');
    expect(result.current).toMatchObject({ text: 'macd(10, 30, 9)', busy: false });
    await act(() => result.current.edit(give(1, '30')));
    expect(asked).toHaveLength(3);
    act(() => result.current.undo?.());
    expect(result.current.text).toBe('macd(10, 26, 9)');
    act(() => result.current.undo?.());
    expect(result.current.undo).toBeNull();
  });

  it('gives the next value to the place the one before left the block at', async () => {
    // Two averages that became equal are one block: the second one's place is the first one's.
    const asked: number[] = [];
    stubApi({
      '/api/schematic/edit': (_url, init) => {
        const { edit } = JSON.parse(init?.body as string) as { edit: { block: number } };
        asked.push(edit.block);
        const text = `close > sma(20) and high < sma(${String(asked.length)})`;
        return jsonResponse({ text, draft: [], whole: true, block: asked.length === 1 ? 1 : 3 });
      },
    });
    const { result } = renderHook(() => useExpressionDraft('close > sma(20) and high < sma(50)'));
    act(() => {
      result.current.accept('close > sma(20) and high < sma(50)');
    });
    const give = (block: number) => ({ do: 'give', block, pin: 0, text: '20' }) as const;
    await act(async () => {
      const first = result.current.edit(give(4));
      const second = result.current.edit(give(4));
      await first;
      const third = result.current.edit(give(1)); // its place after the first
      await Promise.all([second, third]);
    });
    expect(asked).toEqual([4, 1, 3]);
  });

  it('keeps the caret where it is in what did not change', () => {
    const [from, to] = ['rsi(14) < 30 and close > open', 'rsi(7) < 30 and close > open'];
    expect(caretAfter(3, from, to)).toBe(3);
    expect(caretAfter(from.indexOf('close'), from, to)).toBe(to.indexOf('close'));
    expect(caretAfter(from.length, from, to)).toBe(to.length);
    expect(caretAfter(6, from, 'rsi(')).toBe(4);
  });
});
