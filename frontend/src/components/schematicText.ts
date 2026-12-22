import type { Block } from '../api/schematic.ts';
import { format } from './formatNumber.ts';

/** A block's value on the bar at `at` (undefined: no bar, or a drawing alone). */
export interface BlockValue {
  /** A true/false: `1`, `0` or `-` (undecided); null: a number, or no bar. */
  state: string | null;
  text: string;
}

export function valueOf(block: Block, at: number | undefined, decimals: number): BlockValue {
  if (at === undefined || at < 0) return { state: null, text: '' };
  if (block.kind == null) {
    const state = block.states?.charAt(at) ?? '';
    return { state: state === '' ? null : state, text: state === '-' ? 'x' : state };
  }
  const value = block.values?.[at];
  if (value === undefined) return { state: null, text: '' };
  const name = value === null ? undefined : block.names?.[String(value)];
  const options = block.kind === 'price' ? { decimals } : {};
  return { state: null, text: name ?? format(value, block.kind, options) };
}

const WORDS: Readonly<Record<string, string>> = { 1: 'true', 0: 'not true', x: 'undecided' };

/** A value in words, for the readout and a screen reader ('': no bar). */
export const inWords = (value: BlockValue) =>
  value.state === null ? value.text : (WORDS[value.text] ?? value.text);

/** The smallest of `shown` that holds the text from `start` to `end` of a line (null: none). */
export function blockAt(
  blocks: readonly Block[],
  line: number,
  start: number,
  end: number,
  shown: ReadonlySet<number>,
): number | null {
  let best: { id: number; size: number } | null = null;
  blocks.forEach((b, id) => {
    if (!shown.has(id)) return;
    for (const p of b.places) {
      const size = p.end - p.start;
      // Two of one size (a saved expression and its parts): the later, which reads the other.
      if (p.line === line && p.start <= start && end <= p.end && size <= (best?.size ?? Infinity))
        best = { id, size };
    }
  });
  return (best as { id: number } | null)?.id ?? null;
}
