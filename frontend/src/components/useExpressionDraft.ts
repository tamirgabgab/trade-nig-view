import { useState } from 'react';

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

/** The text and the drawing of an expression with one undo for both. */
export function useExpressionDraft(text: string) {
  const [history, setHistory] = useState<History>(() => ({
    past: [],
    now: typedStep(text, { text, drawn: null, loose: [], ahead: true }),
    future: [],
    typed: 0,
  }));
  const [busy, setBusy] = useState(false);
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
  /** Make a change of the drawing: the block to mark in the new one, or null when it is refused. */
  const edit = async (change: SchematicEdit) => {
    if (busy || now.ahead || now.drawn === null) return null;
    setBusy(true);
    try {
      const got = await editSchematic(now.drawn, now.loose, change);
      const step: Step = {
        text: got.whole ? got.text : now.text,
        drawn: got.text,
        loose: got.draft,
        ahead: false,
      };
      setHistory((h) => (h.now === now ? push(h, step) : h));
      setError(null);
      return { text: step.text, lines: [got.text, ...got.draft], block: got.block };
    } catch (e) {
      setError(errorText(e));
      return null;
    } finally {
      setBusy(false);
    }
  };
  return {
    ...now,
    /** The drawing is not an expression yet, so the text is the one before it. */
    unfinished: !now.ahead && now.drawn !== now.text,
    type,
    accept,
    undo: past.length > 0 ? undo : null,
    redo: future.length > 0 ? redo : null,
    forget,
    edit,
    busy,
    error,
    clearError: () => {
      setError(null);
    },
  };
}
export type ExpressionDraft = ReturnType<typeof useExpressionDraft>;
