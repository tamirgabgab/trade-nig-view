import type { Block } from '../api/schematic.ts';
import styles from './RuleText.module.css';
import { blockAt } from './schematicText.ts';

/** The rule's text under its schematic (LK12): the marked block's places in it are marked, and a
 *  click on a part marks its block (with the keyboard: the blocks themselves). */
export function RuleText({
  lines,
  blocks,
  shown,
  selected,
  onSelect,
}: {
  lines: readonly string[];
  blocks: readonly Block[];
  /** The blocks that are drawn: a part inside a folded one marks that one. */
  shown: ReadonlySet<number>;
  selected: number | null;
  onSelect: (id: number) => void;
}) {
  const places = selected === null ? [] : (blocks[selected]?.places ?? []);
  return (
    <ol className={styles.lines} aria-label="The rule’s text">
      {lines.map((line, n) => {
        const cuts = blocks.flatMap((b) =>
          b.places.flatMap((p) => (p.line === n ? [p.start, p.end] : [])),
        );
        const edges = [...new Set([0, ...cuts, line.length])].sort((a, b) => a - b);
        return (
          <li key={n}>
            {edges.slice(1).map((end, i) => {
              const start = edges[i] ?? 0;
              const marked = places.some((p) => p.line === n && p.start <= start && end <= p.end);
              const Part = marked ? 'mark' : 'span';
              return (
                <Part
                  key={start}
                  onClick={() => {
                    const id = blockAt(blocks, n, start, end, shown);
                    if (id !== null) onSelect(id);
                  }}
                >
                  {line.slice(start, end)}
                </Part>
              );
            })}
          </li>
        );
      })}
    </ol>
  );
}
