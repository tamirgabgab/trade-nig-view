import { useQuery } from '@tanstack/react-query';

import type { Interval } from './bars.ts';
import { apiGet, apiPost, checked, type Schemas } from './client.ts';
import { useRuleQuery } from './ruleQuery.ts';

/**
 * The gate schematic (LK12, ADR 0233), `POST /api/schematic`: a rule as blocks and wires, each
 * block with its value on the bars up to one of the chart's. The backend cuts the rule and
 * evaluates it; the page lays it out and draws it.
 */
export type Schematic = Schemas['SchematicResponse'];
export type Block = Schemas['Block'];
export type SchematicBody = Schemas['SchematicRequest'];

/** A change of a drawing (LK13): the backend makes it and writes the expression again. */
export type SchematicEdit = Schemas['SchematicEditRequest']['edit'];
export type SchematicEdited = Schemas['SchematicEdited'];
/** A block that can be added. */
export type Template = Schemas['Template'];

/** The expression of an empty drawing: one empty pin, as the backend writes it. */
export const NOTHING = '_truth';

export const editSchematic = (text: string, draft: readonly string[], edit: SchematicEdit) =>
  apiPost(
    '/schematic/edit',
    { text, draft, edit },
    (body) => checked(body, 'whole', 'schematic') as SchematicEdited,
  );

/** The blocks that can be added on `interval`'s bars, the saved expressions too. */
export const useTemplates = (interval: Interval) =>
  useQuery({
    queryKey: ['/schematic', 'blocks', interval],
    queryFn: ({ signal }) =>
      apiGet(
        `/schematic/blocks?interval=${interval}`,
        (body) => (checked(body, 'blocks', 'blocks') as Schemas['SchematicBlocks']).blocks,
        { signal },
      ),
    staleTime: Infinity,
  });

/** Another part of the same symbol's bars. */
const step = (a: SchematicBody, b: SchematicBody) =>
  a.symbol === b.symbol && JSON.stringify(a.of) === JSON.stringify(b.of);
const always = () => true;

/** The schematic of `body`. Another text's drawing stays until this one's is in, where the text is
 *  a `draft`. */
export const useSchematic = (body: SchematicBody | null, live: boolean, draft = false) =>
  useRuleQuery<SchematicBody, Schematic>('/schematic', body, {
    live,
    has: 'blocks',
    keeps: draft ? always : step,
    step,
  });
