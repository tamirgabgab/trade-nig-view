import { useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { editSchematic, NOTHING, type SchematicEdit } from '../api/schematic.ts';

/** An expression being edited, as text and as a drawing (LK13). */
export interface Step {
  /** The text: what Use expression takes. */
  text: string;
  /** The drawing's expression, which may have empty pins (null: the text was never one). */
  drawn: string | null;
  /** The parts of the drawing that are not wired to it. */
  loose: readonly string[];
  /** The text was typed since: the drawing waits for its check. */
  ahead: boolean;
}

/** The drawing of a step, as the lines that the backend tells it by. */
export const linesOf = (step: Pick<Step, 'drawn' | 'loose'>) =>
  [step.drawn, ...step.loose].join('\n');

/** What a change of the drawing made: of which step, the one after it, and the block to mark there. */
interface Change {
  from: Step;
  step: Step;
  block: number | null;
}

/** A change on its way: a value given to a block (its place in the last step), or another one (null). */
interface Going {
  gives: number | null;
  done: Promise<Change | null>;
}

interface History {
  past: readonly Step[];
  now: Step;
  future: readonly Step[];
  /** When the last key was typed: the ones right after it are one step with it. */
  typed: number;
}

const BURST_MS = 1000;
const MOST = 200;

const typedStep = (text: string, now: Step): Step =>
  text.trim() === ''
    ? { ...now, text, drawn: NOTHING, ahead: false }
    : { ...now, text, ahead: true };

/** Where the caret at `at` is once `from` is `to`: before what changed, or as far from the end. */
export function caretAfter(at: number, from: string, to: string): number {
  let same = 0;
  while (same < at && from[same] === to[same]) same += 1;
  return same === at ? at : Math.max(at + to.length - from.length, same);
}

/** The text and the drawing of an expression with one undo for both. `onText`: a change of the
 *  drawing is about to rewrite the text. While one is on its way (`busy`) nothing else changes, but
 *  for the block that is given a value: its next change waits its turn, and goes to the place that
 *  the one before left the block at (two blocks that became equal are one). */
export function useExpressionDraft(text: string, onText?: (from: string, to: string) => void) {
  const [history, setHistory] = useState<History>(() => ({
    past: [],
    now: typedStep(text, { text, drawn: null, loose: [], ahead: true }),
    future: [],
    typed: 0,
  }));
  const [busy, setBusy] = useState(false);
  const going = useRef<Going | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { now, past, future } = history;

  const push = (h: History, next: Step, typed = 0): History => ({
    past: [...h.past, h.now].slice(-MOST),
    now: next,
    future: [],
    typed,
  });
  /** The text as it is typed (`whole`: a step of its own, an inserted name). */
  const type = (next: string, whole = false) => {
    if (busy) return;
    const at = Date.now();
    setError(null);
    setHistory((h) => {
      if (next === h.now.text) return h;
      const step = typedStep(next, h.now);
      return !whole && at - h.typed < BURST_MS
        ? { ...h, now: step, future: [], typed: at }
        : push(h, step, whole ? 0 : at);
    });
  };
  /** The check took the text: it is the drawing. */
  const accept = (checked: string) => {
    setHistory((h) =>
      h.now.ahead && h.now.text === checked
        ? { ...h, now: { ...h.now, drawn: checked, ahead: false } }
        : h,
    );
  };
  const undo = () => {
    setError(null);
    setHistory((h) => {
      const last = h.past.at(-1);
      if (last === undefined) return h;
      return { past: h.past.slice(0, -1), now: last, future: [h.now, ...h.future], typed: 0 };
    });
  };
  const redo = () => {
    setError(null);
    setHistory((h) => {
      const [next, ...rest] = h.future;
      if (next === undefined) return h;
      return { past: [...h.past, h.now], now: next, future: rest, typed: 0 };
    });
  };
  const forget = () => {
    setError(null);
    setHistory((h) => push(h, { ...h.now, loose: [] }));
  };
  const send = async (from: Step, change: SchematicEdit): Promise<Change | null> => {
    try {
      const got = await editSchematic(from.drawn ?? NOTHING, from.loose, change);
      const step: Step = {
        text: got.whole ? got.text : from.text,
        drawn: got.text,
        loose: got.draft,
        ahead: false,
      };
      onText?.(from.text, step.text);
      // The same value again (Enter, and then the field is left) is no step.
      if (linesOf(step) !== linesOf(from)) setHistory((h) => push(h, step));
      setError(null);
      return { from, step, block: got.block };
    } catch (e) {
      setError(errorText(e));
      return null;
    }
  };
  /** Make a change of the drawing (null: it is refused, or the drawing waits for something). */
  const edit = async (change: SchematicEdit) => {
    const before = going.current;
    if (before === null ? now.ahead || now.drawn === null : before.gives !== change.block)
      return null;
    const done =
      before === null
        ? send(now, change)
        : before.done.then((made) =>
            made === null
              ? null
              : send(made.step, { ...change, block: made.block ?? change.block }),
          );
    const mine: Going = { gives: change.do === 'give' ? change.block : null, done };
    going.current = mine;
    setBusy(true);
    const made = await done;
    if (going.current === mine) {
      going.current = null;
      setBusy(false);
    } else if (going.current.gives !== null) going.current.gives = made?.block ?? null;
    return made;
  };
  return {
    ...now,
    /** The drawing is not an expression yet, so the text is the one before it. */
    unfinished: !now.ahead && now.drawn !== now.text,
    type,
    accept,
    undo: past.length > 0 && !busy ? undo : null,
    redo: future.length > 0 && !busy ? redo : null,
    forget,
    edit,
    /** The text once the change on its way is made (null: it is refused). */
    settled: async () =>
      going.current === null ? now.text : ((await going.current.done)?.step.text ?? null),
    busy,
    error,
    clearError: () => {
      setError(null);
    },
  };
}
export type ExpressionDraft = ReturnType<typeof useExpressionDraft>;
