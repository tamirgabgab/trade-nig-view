import { useMemo, useState } from 'react';

import type { Block } from '../api/schematic.ts';
import { reached, startsFolded } from './schematicLayout.ts';

/** Which blocks of a schematic are folded and which are drawn (LK12): as it starts, but for those
 *  folded or opened by hand. These are kept by their text (and which of its blocks it is: a rule's
 *  gates have one name), so an edit of the rule keeps them. */
export function useFolds(blocks: readonly Block[], root: number) {
  const [toggled, setToggled] = useState<ReadonlySet<string>>(new Set());
  const { folded, shown, keys } = useMemo(() => {
    const seen = new Map<string, number>();
    const keys = blocks.map(({ text }) => {
      seen.set(text, (seen.get(text) ?? 0) + 1);
      return `${String(seen.get(text))} ${text}`;
    });
    const start = startsFolded(blocks, root);
    const isFolded = (id: number) => start.has(id) !== toggled.has(keys[id] ?? '');
    return { folded: isFolded, shown: reached(blocks, root, isFolded), keys };
  }, [blocks, root, toggled]);
  const toggle = (id: number) => {
    const key = keys[id] ?? '';
    setToggled((before) => {
      const next = new Set(before);
      if (!next.delete(key)) next.add(key);
      return next;
    });
  };
  return { folded, shown, toggle };
}
export type Folds = ReturnType<typeof useFolds>;
