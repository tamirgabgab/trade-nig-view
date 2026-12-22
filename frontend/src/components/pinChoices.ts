import type { Block, Template } from '../api/schematic.ts';
import type { PinRef } from './Schematic.tsx';
import { isEmpty, reached } from './schematicLayout.ts';
import type { SearchGroup } from './SearchDialog.tsx';

/** What can come into an input: a block that is drawn, or a text with blocks of its own. */
export interface PinChoice {
  key: string;
  label: string;
  name: string;
  /** Null: the input is left empty. */
  give: { source: number } | { text: string; between: boolean } | null;
}

const NUMBER = /^-?\d+(\.\d+)?$/;

/**
 * What an input's list offers (LK13), only what fits it: on a wire the blocks that can go in
 * between, the blocks already drawn (the loose ones first), then every other block by its group,
 * and what is typed. The best match is first: a name that begins as it is typed.
 */
export function pinChoices(
  { block, pin }: PinRef,
  blocks: readonly Block[],
  loose: readonly number[],
  templates: readonly Template[],
  query: string,
): SearchGroup<PinChoice>[] {
  const at = blocks[block]?.pins[pin];
  if (at === undefined) return [];
  const kindOf = (b: Block) => (b.kind == null ? 'bool' : 'number');
  const fits = (kind: string) => at.takes == null || at.takes === kind;
  const own = at.block == null ? undefined : blocks[at.block];
  const comes = isEmpty(at)
    ? null
    : own !== undefined
      ? kindOf(own)
      : /^(true|false)$/.test(at.text ?? '')
        ? 'bool'
        : 'number';

  const drawn = blocks
    .flatMap((b, id) =>
      b.edit != null &&
      b.op !== 'result' &&
      id !== at.block &&
      fits(kindOf(b)) &&
      !reached(blocks, id, () => false).has(block)
        ? [id]
        : [],
    )
    .sort((a, b) => Number(loose.includes(b)) - Number(loose.includes(a)));
  const added = (t: Template, between: boolean): PinChoice => ({
    key: `${between ? 'between' : 'new'} ${t.text}`,
    label: t.label,
    name: t.name,
    give: { text: t.text, between },
  });
  const groups = new Map<string, PinChoice[]>();
  if (comes !== null)
    groups.set(
      'On this wire, before what is there',
      templates
        .filter((t) => fits(t.kind) && t.takes.some((k) => k === comes))
        .map((t) => added(t, true)),
    );
  groups.set(
    'Already in the drawing',
    drawn.map((id) => ({
      key: `block ${String(id)}`,
      label: blocks[id]?.text ?? '',
      name: loose.includes(id) ? 'Loose' : 'Used twice, it is one block',
      give: { source: id },
    })),
  );
  if (comes !== null)
    groups.set('This input', [
      { key: 'empty', label: 'Disconnect', name: 'Leaves the input empty', give: null },
    ]);
  for (const t of templates.filter((t) => fits(t.kind))) {
    const group = comes === null ? t.group : `Instead: ${t.group}`;
    groups.set(group, [...(groups.get(group) ?? []), added(t, false)]);
  }

  const typed = query.trim();
  const words = typed.toLowerCase().split(/\s+/);
  const rank = ({ label, name }: PinChoice) => {
    const own = label.toLowerCase();
    if (own === typed.toLowerCase()) return 0;
    if (own.startsWith(typed.toLowerCase())) return 1;
    return words.every((w) => `${own} ${name.toLowerCase()}`.includes(w)) ? 2 : 3;
  };
  const found = [...groups]
    .map(([label, items]) => ({
      label,
      items: items.filter((i) => rank(i) < 3).sort((a, b) => rank(a) - rank(b)),
    }))
    .filter((g) => g.items.length > 0);
  if (typed === '') return found;
  const best = (g: SearchGroup<PinChoice>) => Math.min(...g.items.map(rank));
  found.sort((a, b) => best(a) - best(b));
  const write: SearchGroup<PinChoice> = {
    label: 'As typed',
    items: [
      {
        key: 'typed',
        label: typed,
        name: 'A number or an expression',
        give: { text: typed, between: false },
      },
    ],
  };
  return NUMBER.test(typed) ? [write, ...found] : [...found, write];
}
