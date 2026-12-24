import { Redo2, Undo2 } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';

import type { Interval } from '../api/bars.ts';
import { type SchematicBody, type SchematicEdit, useSchematic } from '../api/schematic.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { BlockEditor } from './BlockEditor.tsx';
import { Button } from './Button.tsx';
import styles from './ExpressionField.module.css';
import { plural } from './formatNumber.ts';
import { IconButton } from './IconButton.tsx';
import { PinDialog } from './PinDialog.tsx';
import { expressionOn, type ExpressionReads } from './ruleTarget.ts';
import { type PinRef, Schematic } from './Schematic.tsx';
import { blockAt } from './schematicText.ts';
import { symbolName } from './symbolName.ts';
import { type ExpressionDraft, linesOf } from './useExpressionDraft.ts';
import { useFolds } from './useFolds.ts';

const NONE = [] as const;
/** What a drawing with no values is asked with. */
const NO_CHART = {
  symbol: '',
  interval: '1D',
  adjusted: true,
  transform: 'none',
} as const;

type Span = readonly [number, number];

/** A block that was given a value: its place in each drawing from the one it was asked in to `to`,
 *  the last one asked for. */
interface Given {
  places: Partial<Record<string, number>>;
  to: string;
}

/**
 * The schematic under the text of the full editor (LK12), with its values on the chart's symbol at
 * the chart's last bar (a replay's: its cursor), read as what is edited reads its own bars. The
 * block at the caret is marked, and a click on a block marks its text. The expression is changed
 * here too (LK13): every change is the backend's, and the text follows it once it is whole.
 */
export function ExpressionSchematic({
  draft,
  wrong,
  interval,
  reads,
  want,
  span,
  onPick,
}: {
  draft: ExpressionDraft;
  /** The text is not an expression: the drawing is of the one before it, and is not changed. */
  wrong: boolean;
  interval: Interval;
  /** Null: it has no bars of its own (a default for every chart), so no values. */
  reads: ExpressionReads | null;
  want: 'bool' | 'any';
  /** What is marked in the text. */
  span: Span;
  onPick: (span: Span) => void;
}) {
  const data = useChartDataStore((s) => s.data);
  const series = reads === null ? null : (data?.series ?? null);
  const last = data?.bars.at(-1);
  const text = draft.drawn;
  const body: SchematicBody | null =
    text === null
      ? null
      : {
          of: { ...expressionOn(text, reads?.interval ?? interval, series ?? NO_CHART), ...reads },
          symbol: series?.symbol ?? null,
          draft: [...draft.loose],
          ...(series === null || last === undefined
            ? {}
            : { to: { time: barSeconds(last.time), interval: series.interval } }),
        };
  const { data: read, error } = useSchematic(body, false, true);
  // The symbol has no such bars: the gates need none. They stay while the next text is read, which
  // has no answer before it to show.
  const [gates, setGates] = useState(false);
  const without = error !== null || (gates && read === undefined);
  if (gates !== without) setGates(without);
  const { data: alone, error: broken } = useSchematic(
    !gates || body === null ? null : { of: body.of, symbol: null, draft: body.draft ?? [] },
    false,
    true,
  );
  const drawn = gates ? alone : read;
  const root = drawn?.root ?? 0;
  const loose = drawn?.loose ?? NONE;
  const blocks = useMemo(() => {
    const all = drawn?.blocks ?? NONE;
    if (want === 'any') return all;
    // A rule is true or false: its result takes no number.
    return all.map((b) =>
      b.op === 'result' ? { ...b, pins: b.pins.map((p) => ({ ...p, takes: 'bool' as const })) } : b,
    );
  }, [drawn, want]);
  const folds = useFolds(blocks, root, loose);

  const key = drawn?.lines.join('\n');
  // Not the drawing of the step before, whose blocks and places are others.
  const asked = linesOf(draft);
  const current = key === asked;
  const inText = current && text === draft.text;
  // The parts of a saved expression stand where its $name does: the text alone does not tell them.
  const [picked, setPicked] = useState<{ id: number; key: string; span: string } | null>(null);
  // The fields of a block that was given a value stay while the next drawing is read, with the
  // focus, what is typed in them and the buttons under them.
  const [given, setGiven] = useState<Given | null>(null);
  const kept = !current && key !== undefined && given?.to === asked ? given.places[key] : undefined;
  const now = kept === undefined ? undefined : given?.places[asked];
  const selected = !current
    ? (kept ?? null)
    : picked?.key === key && picked.span === String(span)
      ? picked.id
      : inText
        ? blockAt(blocks, 0, span[0], span[1], folds.shown)
        : null;

  const [opened, setOpened] = useState<PinRef | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const refocus = useRef(false);
  // A change made in the drawing leaves the focus there, on the block that it marked; so does an
  // undo that takes the focused block away, or the next key would be the chart's.
  useEffect(() => {
    if (!current) return;
    const on = document.activeElement;
    const lost = on === null || on === document.body;
    const here = refocus.current && on?.closest('[data-block], [data-pin]') != null;
    refocus.current = false;
    if (lost || here)
      box.current?.querySelector<SVGGElement>('[data-block][tabindex="0"]')?.focus();
  }, [key, current]);

  if (drawn === undefined)
    return broken === null ? null : (
      <p className={styles.wrong} role="alert">
        {broken.message}
      </p>
    );
  const edit = async (change: SchematicEdit) => {
    const got = await draft.edit(now === undefined ? change : { ...change, block: now });
    if (got === null) return false;
    setOpened(null);
    const { block } = got;
    const next = linesOf(got.step);
    if (change.do === 'give' && block !== null && key !== undefined) {
      // Made of a later step than the drawing it was asked in: the one before it left the places.
      const first = linesOf(got.from) === key ? { [key]: change.block } : undefined;
      setGiven((g) => ({ places: { ...(first ?? g?.places), [next]: block }, to: next }));
    }
    if (document.activeElement instanceof HTMLTextAreaElement) return true; // on to the text already
    const end: Span = [got.step.text.length, got.step.text.length];
    if (block !== null) setPicked({ id: block, key: next, span: String(end) });
    refocus.current = true;
    onPick(end);
    return true;
  };
  const open = (pin: PinRef) => {
    draft.clearError();
    setOpened(pin);
  };
  return (
    <div className={styles.drawing} ref={box}>
      <Schematic
        blocks={blocks}
        root={root}
        loose={loose}
        folds={folds}
        at={drawn.time.length === 0 ? undefined : drawn.time.length - 1}
        decimals={data?.decimals ?? 2}
        selected={selected}
        onSelect={(id) => {
          if (key === undefined || !current) return;
          const place = inText ? blocks[id]?.places.find((p) => p.line === 0) : undefined;
          const at: Span = place === undefined ? span : [place.start, place.end];
          setPicked({ id, key, span: String(at) });
          if (place !== undefined) onPick(at);
        }}
        label="Schematic of the expression"
        wiring={
          wrong || !current
            ? null
            : {
                opened,
                onPin: open,
                onWire: (pin, source) => void edit({ do: 'wire', ...pin, source, between: false }),
                onRemove: (block) => void edit({ do: 'remove', block }),
              }
        }
        tools={
          <span className={styles.history}>
            <IconButton
              label="Undo the last change"
              shortcut="Ctrl+Z"
              icon={<Undo2 size={16} />}
              disabled={draft.undo === null}
              onClick={() => draft.undo?.()}
            />
            <IconButton
              label="Redo the change"
              shortcut="Ctrl+Y"
              icon={<Redo2 size={16} />}
              disabled={draft.redo === null}
              onClick={() => draft.redo?.()}
            />
          </span>
        }
      />
      {opened !== null && current && (
        <PinDialog
          at={opened}
          blocks={blocks}
          loose={loose}
          interval={interval}
          error={draft.error}
          onEdit={(change) => void edit(change)}
          onClose={() => {
            draft.clearError();
            setOpened(null);
          }}
        />
      )}
      {draft.error !== null && opened === null && (
        <p className={styles.wrong} role="alert">
          {draft.error}
        </p>
      )}
      {wrong ? (
        <p className={styles.check}>
          This is the last text that was an expression. Correct the text to change the drawing.
        </p>
      ) : selected === null ? (
        <p className={styles.check}>
          Click a block to change it, or an input or a wire to put a block there. Drag from a
          block’s output to an input to wire it.
        </p>
      ) : (
        <BlockEditor
          key={selected}
          id={selected}
          blocks={blocks}
          settled={current && !draft.busy}
          onPin={(pin) => {
            open({ block: now ?? selected, pin });
          }}
          onEdit={edit}
        />
      )}
      {draft.unfinished && (
        <p className={styles.waits} role="status">
          {draft.text.trim() === ''
            ? 'The drawing is not an expression yet: fill its empty inputs.'
            : 'The drawing has an empty input. Until it is filled, Use expression takes the text above.'}
        </p>
      )}
      {loose.length > 0 && (
        <p className={styles.check}>
          {plural(loose.length, 'loose part')}, not in the expression.{' '}
          <Button size="sm" disabled={draft.busy} onClick={draft.forget}>
            Remove the loose parts
          </Button>
        </p>
      )}
      <p className={styles.check}>
        {series === null || drawn.time.length === 0
          ? `The gates of the expression.${error === null ? '' : ` No values: ${error.message}`}`
          : `The gates of the expression, with their values on ${symbolName(series.symbol)}’s last ${drawn.interval} bar: 1 is true, 0 is not, x is undecided.`}
      </p>
    </div>
  );
}
