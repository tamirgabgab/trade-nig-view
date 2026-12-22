import type { Schemas } from './client.ts';
import { useRuleQuery } from './ruleQuery.ts';

/**
 * The gate schematic (LK12, ADR 0233), `POST /api/schematic`: a rule as blocks and wires, each
 * block with its value on the bars up to one of the chart's. The backend cuts the rule and
 * evaluates it; the page lays it out and draws it.
 */
export type Schematic = Schemas['SchematicResponse'];
export type Block = Schemas['Block'];
export type SchematicBody = Schemas['SchematicRequest'];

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
