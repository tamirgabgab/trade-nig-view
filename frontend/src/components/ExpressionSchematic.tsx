import { useState } from 'react';

import type { Interval } from '../api/bars.ts';
import { type SchematicBody, useSchematic } from '../api/schematic.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import styles from './ExpressionField.module.css';
import { expressionOn, type ExpressionReads } from './ruleTarget.ts';
import { Schematic } from './Schematic.tsx';
import { blockAt } from './schematicText.ts';
import { useFolds } from './useFolds.ts';

const NONE = [] as const;
/** What a drawing with no values is asked with. */
const NO_CHART = {
  symbol: '',
  interval: '1D',
  adjusted: true,
  transform: 'none',
} as const;

/**
 * The schematic under the text of the full editor (LK12), with its values on the chart's symbol at
 * the chart's last bar (a replay's: its cursor), read as what is edited reads its own bars. The
 * block at the caret is marked, and a click on a block marks its text.
 */
export function ExpressionSchematic({
  text,
  interval,
  reads,
  span,
  onPick,
}: {
  /** The last text that is an expression. */
  text: string;
  interval: Interval;
  /** Null: it has no bars of its own (a default for every chart), so no values. */
  reads: ExpressionReads | null;
  /** What is marked in the text (null: another text is being typed). */
  span: readonly [number, number] | null;
  onPick: (span: readonly [number, number], moved: boolean) => void;
}) {
  const data = useChartDataStore((s) => s.data);
  const series = reads === null ? null : (data?.series ?? null);
  const last = data?.bars.at(-1);
  const body: SchematicBody = {
    of: { ...expressionOn(text, reads?.interval ?? interval, series ?? NO_CHART), ...reads },
    symbol: series?.symbol ?? null,
    ...(series === null || last === undefined
      ? {}
      : { to: { time: barSeconds(last.time), interval: series.interval } }),
  };
  const { data: read, error } = useSchematic(body, false, true);
  // The symbol has no such bars: the gates need none.
  const { data: alone } = useSchematic(
    error === null ? null : { of: body.of, symbol: null },
    false,
    true,
  );
  const drawn = error === null ? read : alone;
  const blocks = drawn?.blocks ?? NONE;
  const root = drawn?.root ?? 0;
  const folds = useFolds(blocks, root);
  // The parts of a saved expression stand where its $name does: the text alone does not tell them.
  const [picked, setPicked] = useState<{ id: number; text: string; span: string } | null>(null);
  // The drawing of a text typed before: its places are not this one's.
  const current = span !== null && drawn?.lines[0] === text;
  const selected = !current
    ? null
    : picked?.text === text && picked.span === String(span)
      ? picked.id
      : blockAt(blocks, 0, span[0], span[1], folds.shown);
  if (drawn === undefined || blocks.length < 2) return null;
  return (
    <div className={styles.drawing}>
      <Schematic
        blocks={blocks}
        root={root}
        folds={folds}
        at={drawn.time.length === 0 ? undefined : drawn.time.length - 1}
        decimals={data?.decimals ?? 2}
        selected={selected}
        onSelect={(id, moved) => {
          const place = blocks[id]?.places[0];
          if (!current || place === undefined) return;
          const at = [place.start, place.end] as const;
          setPicked({ id, text, span: String(at) });
          onPick(at, moved);
        }}
        label="Schematic of the expression"
      />
      <p className={styles.check}>
        {series === null || drawn.time.length === 0
          ? `The gates of the expression.${error === null ? '' : ` No values: ${error.message}`}`
          : `The gates of the expression, with their values on ${series.symbol}’s last ${drawn.interval} bar: 1 is true, 0 is not, x is undecided.`}
      </p>
    </div>
  );
}
