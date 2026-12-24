import { useQueryClient } from '@tanstack/react-query';
import { useContext, useLayoutEffect, useRef, useState } from 'react';

import type { Interval } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import {
  checkLine,
  deleteExpression,
  EXPRESSIONS_KEY,
  MAX_EXPRESSION,
  saveExpression,
  useExpressionCheck,
  useExpressions,
} from '../api/expressions.ts';
import { useIndicatorList } from '../api/indicators.ts';
import { Button } from './Button.tsx';
import styles from './ExpressionField.module.css';
import { ExpressionSchematic } from './ExpressionSchematic.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { redoes, undoes } from './keyTarget.ts';
import { useDebounced } from './lab/useDebounced.ts';
import { ModalShell } from './ModalShell.tsx';
import { RememberedNames } from './rememberedNames.ts';
import type { ExpressionReads } from './ruleTarget.ts';
import { caretAfter, useExpressionDraft } from './useExpressionDraft.ts';

/** The word being typed before the caret (a name, a saved one's `$name`, a remembered `@name`). */
const WORD = /[$@A-Za-z_][A-Za-z0-9_]*$/;
const SHOWN = 10;
/** The expression indicators read an expression: not one inside another (the backend refuses). */
const OWN = new Set(['expr', 'expr_price']);

/**
 * The full editor of an expression (NT3): a wide text with completion of the language's names
 * (from the backend), the indicators and the saved expressions; the live check; and the saved
 * expressions themselves (insert one as `$name`, save this text under a name, delete one). Under
 * the text its drawing, which changes it too (LK13): one undo goes back over both. It is not a
 * form: Enter here never submits the dialog it was opened from.
 */
export function ExpressionEditor({
  text,
  interval,
  reads,
  want,
  onApply,
  onClose,
}: {
  text: string;
  interval: Interval;
  /** The bars its drawing is read on, where they are not the chart's (null: none, LK12). */
  reads: ExpressionReads | null;
  want: 'bool' | 'any';
  /** A promise that fails keeps the editor open, with the reason. */
  onApply: (text: string) => void | Promise<void>;
  onClose: () => void;
}) {
  const client = useQueryClient();
  const area = useRef<HTMLTextAreaElement>(null);
  const placed = useRef<number | null>(null);
  // the caret after an insert, set as the text is committed: before the next key, not a frame later
  useLayoutEffect(() => {
    const at = placed.current;
    if (at === null) return;
    placed.current = null;
    area.current?.focus();
    area.current?.setSelectionRange(at, at);
  });
  const [[caret, end], setSpan] = useState<readonly [number, number]>([text.length, text.length]);
  const drawing = useExpressionDraft(text, (from, to) => {
    const typing = area.current;
    if (typing === null || document.activeElement !== typing) return;
    const at = caretAfter(typing.selectionStart, from, to);
    setSpan([at, at]);
    placed.current = at;
  });
  const draft = drawing.text;
  const [name, setName] = useState('');
  const [deleting, setDeleting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const listed = useExpressions().data;
  const remembered = useContext(RememberedNames);
  const indicators = (useIndicatorList().data ?? []).filter((i) => !OWN.has(i.id));
  const settled = useDebounced(draft, 300);
  const check = useExpressionCheck(settled, interval).data;
  const line = checkLine(check, want);
  // The schematic keeps the last text that was an expression.
  if (check?.ok === true && drawing.ahead && settled === draft) drawing.accept(settled);

  const word = WORD.exec(draft.slice(0, caret))?.[0] ?? '';
  const words = [
    ...(listed?.expressions ?? []).map((e) => `$${e.name}`),
    ...remembered.map((n) => `@${n}`),
    ...(listed?.functions ?? []).map((f) => `${f}(`),
    ...indicators.map((i) => `${i.id}(`),
    ...(listed?.names ?? []),
  ];
  const suggestions =
    word === '' ? [] : words.filter((w) => w.startsWith(word) && w !== word).slice(0, SHOWN);

  const insert = (piece: string, replace = word.length) => {
    const start = caret - replace;
    const next = `${draft.slice(0, start)}${piece}${draft.slice(caret)}`.slice(0, MAX_EXPRESSION);
    const at = Math.min(start + piece.length, next.length);
    drawing.type(next, true);
    setSpan([at, at]);
    placed.current = at;
  };
  const refresh = async () => {
    await client.invalidateQueries({ queryKey: EXPRESSIONS_KEY });
    await client.invalidateQueries({ queryKey: ['/schematic'] }); // a $name's text is not in its key
  };
  const use = async () => {
    const whole = await drawing.settled(); // a parameter left by this very click is on its way
    if (whole === null) return; // refused, and the drawing says why
    try {
      await onApply(whole);
    } catch (e) {
      setError(errorText(e));
    }
  };
  const save = async () => {
    const key = name.trim();
    const old = listed?.expressions.find((e) => e.name === key);
    const whole = await drawing.settled();
    if (whole === null) return;
    try {
      await saveExpression(key, whole, old?.revision ?? 0);
      setName('');
      setError(null);
    } catch (e) {
      setError(errorText(e));
    }
    await refresh();
  };
  const remove = async (n: string, revision: number) => {
    try {
      await deleteExpression(n, revision);
      setError(null);
    } catch (e) {
      setError(errorText(e));
    }
    setDeleting(null);
    await refresh();
  };

  return (
    <ModalShell
      title="Expression"
      onClose={onClose}
      initialFocus={area}
      guide="guide-chart#expressions"
      className={styles.dialog}
    >
      <div
        className={styles.body}
        tabIndex={-1} // a click between its fields keeps the keys here
        onKeyDown={(e) => {
          // A letter on a block is not the app's symbol search under the editor.
          const bare = !e.ctrlKey && !e.metaKey && !e.altKey;
          if (bare && e.key !== 'Escape' && e.key !== 'Tab') e.stopPropagation();
          const run = undoes(e) ? drawing.undo : redoes(e) ? drawing.redo : undefined;
          // A one-line field (a parameter, the name) has its own undo.
          if (run === undefined || (e.target as Element).tagName === 'INPUT') return;
          e.preventDefault();
          e.stopPropagation(); // not the chart's undo
          run?.();
        }}
      >
        <label>
          Expression
          <textarea
            ref={area}
            className={styles.text}
            aria-label="Expression text"
            value={draft}
            readOnly={drawing.busy}
            maxLength={MAX_EXPRESSION}
            spellCheck={false}
            onChange={(e) => {
              drawing.type(e.target.value);
              setSpan([e.target.selectionStart, e.target.selectionEnd]);
            }}
            onSelect={(e) => {
              setSpan([e.currentTarget.selectionStart, e.currentTarget.selectionEnd]);
            }}
            onKeyDown={(e) => {
              const first = suggestions[0];
              if (e.key === 'Tab' && !e.shiftKey && first !== undefined) {
                e.preventDefault(); // Tab takes the first suggestion
                insert(first);
              }
            }}
          />
        </label>
        {suggestions.length > 0 && (
          <ul className={styles.suggestions} aria-label="Suggestions">
            {suggestions.map((s) => (
              <li key={s}>
                <Button
                  size="sm"
                  onClick={() => {
                    insert(s);
                  }}
                >
                  {s}
                </Button>
              </li>
            ))}
          </ul>
        )}
        {/* Its place is kept while a text is checked: the drawing under it must not move, or a wire
            that is being dragged lands on another input. */}
        <p className={line?.wrong === true ? styles.wrong : styles.check} aria-live="polite">
          {(draft.trim() !== '' && line?.text) || '\u00a0'}
        </p>
        <ExpressionSchematic
          draft={drawing}
          wrong={drawing.ahead && settled === draft && check?.ok === false}
          interval={interval}
          reads={reads}
          want={want}
          span={[caret, end]}
          onPick={(span) => {
            setSpan(span);
            area.current?.setSelectionRange(...span);
          }}
        />
        {remembered.length > 0 && (
          <p className={styles.check}>
            Remembered by the state machine: {remembered.map((n) => `@${n}`).join(', ')}.
          </p>
        )}
        <p className={styles.check}>
          Prices, volume, any indicator (sma(20), bb(20, 2).upper), numbers, hour, minute, weekday,
          month, days_to(&quot;holiday&quot;); + − * / **, comparisons, and, or, not; lag, change,
          pct, mean, std, zscore, highest, lowest, slope, abs, min, max, log, sqrt, rising, falling,
          cross_above, cross_below, sign, clip, percentile_rank, if(c, a, b). Over time: a then b
          within 5, within 3 to 10, within 5 while c; within(c, 5), held(c, 5), count(c, 20),
          bars_since(c), rose(c), fell(c). Gates: at_least(2, a, b, c), score(a, 2, b, 0.5) &gt;= 2,
          schmitt(rsi(14), 30, 35). Memory: latch(set, reset), toggle(c, reset), value_when(c, x),
          highest_since(c, x), lowest_since(c, x), count_since(c, reset). Up to 500 characters; a
          saved one is $name, written out when the rule is saved.
        </p>
        <h3 className={styles.heading}>Saved expressions</h3>
        {(listed?.expressions.length ?? 0) === 0 ? (
          <p className={styles.check}>None yet: save this one under a name below.</p>
        ) : (
          <div className={styles.saved} role="list" aria-label="Saved expressions">
            {listed?.expressions.map((e) => (
              <div key={e.name} role="listitem" className={styles.item}>
                <span>${e.name}</span>
                <code title={e.text}>{e.text}</code>
                <Button
                  size="sm"
                  onClick={() => {
                    insert(`$${e.name}`, 0);
                  }}
                >
                  Insert ${e.name}
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  onClick={() => {
                    if (deleting === e.name) void remove(e.name, e.revision);
                    else setDeleting(e.name);
                  }}
                >
                  {deleting === e.name ? `Delete $${e.name} now` : 'Delete'}
                </Button>
              </div>
            ))}
          </div>
        )}
        <div className={styles.saveAs}>
          <label>
            Save as
            <input
              className={panel.control}
              aria-label="Expression name"
              value={name}
              maxLength={32}
              placeholder="trend"
              onChange={(e) => {
                setName(e.target.value);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault(); // not the dialog underneath's submit
                  if (name.trim() !== '') void save();
                }
              }}
            />
          </label>
          <Button disabled={name.trim() === '' || draft.trim() === ''} onClick={() => void save()}>
            Save expression
          </Button>
        </div>
        {error !== null && (
          <p className={styles.wrong} role="alert">
            {error}
          </p>
        )}
        <div className={styles.actions}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" onClick={() => void use()}>
            Use expression
          </Button>
        </div>
      </div>
    </ModalShell>
  );
}
