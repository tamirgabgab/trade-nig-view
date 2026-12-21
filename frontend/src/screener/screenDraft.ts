import type { Interval } from '../api/bars.ts';
import { writtenOut } from '../api/expressions.ts';
import type { HigherInterval } from '../api/indicators.ts';
import type { ScreenFields, ScreenFilters } from '../api/screens.ts';
import type { FieldOption } from '../components/OperandPicker.tsx';
import { IS_TRUE, type Ref, type Row } from '../components/ruleDraft.ts';

/**
 * The screener's draft (LP9): groups of rows whose operands name their indicator directly (as the
 * rule editor's draft), so a row is edited alone; `toBody` numbers the indicators once each.
 */

export type GroupOp = 'and' | 'or' | 'xor';
export interface Group {
  op: GroupOp;
  rows: Row[];
}

type Filters = ScreenFilters;
type FilterRow = NonNullable<Filters['groups']>[number]['rows'][number];
type Operand = FilterRow['left'];
type Indicator = NonNullable<Filters['indicators']>[number];

/** Indicators that read the whole history (no honest value on a tail) or later bars: a watcher
 *  and an event study refuse them. */
export const UNWATCHABLE: ReadonlySet<string> = new Set(['obv', 'accdist', 'avwap', 'pivots']);

/** A new row: the day's change above 0%. */
export const newRow = (): Row => ({
  left: { kind: 'field', field: 'change_pct' },
  op: 'gt',
  right: { kind: 'value', value: 0 },
});

export const newGroup = (): Group => ({ op: 'and', rows: [newRow()] });

/** The fields as the rows' menus offer them (the regime and the sector by name). */
export const fieldOptions = (fields: ScreenFields | undefined): FieldOption[] =>
  (fields?.fields ?? []).map((f) => ({
    id: f.id,
    label: f.label,
    ...(f.id === 'regime' ? { names: fields?.regimes ?? [], first: -1 } : {}),
    ...(f.id === 'sector' ? { names: fields?.sectors ?? [], first: 0 } : {}),
  }));

/** The API's body of a draft: every indicator once (the same id, params and interval). */
export function toFilters(groups: readonly Group[]): Filters {
  const indicators: Indicator[] = [];
  const keys: string[] = [];
  const operand = (ref: Ref): Operand => {
    const ago = 'ago' in ref ? (ref.ago ?? 0) : 0;
    switch (ref.kind) {
      case 'field':
        return { field: ref.field as NonNullable<Operand['field']>, ago };
      case 'value':
        return { value: ref.value, ago: 0 };
      case 'values':
        return { values: ref.values, ago: 0 };
      case 'price': // the screener offers fields in place of prices
        return { field: 'price', ago };
      case 'expr':
        return { expr: ref.text, ago: 0 };
      case 'indicator': {
        const key = JSON.stringify([ref.id, ref.params, ref.interval]);
        let index = keys.indexOf(key);
        if (index < 0) {
          index = keys.push(key) - 1;
          indicators.push({
            id: ref.id,
            params: ref.params,
            ...(ref.interval === null ? {} : { interval: ref.interval }),
          });
        }
        return { indicator: index, output: ref.output, ago };
      }
    }
  };
  return {
    indicators,
    groups: groups
      .filter((g) => g.rows.length > 0)
      .map((g) => ({
        op: g.op,
        rows: g.rows.map((r): FilterRow =>
          r.op === IS_TRUE // one true/false expression: no operator, no right side
            ? { left: operand(r.left) }
            : { left: operand(r.left), op: r.op, right: operand(r.right) },
        ),
      })),
  };
}

/** The draft of saved filters. */
export function fromFilters(filters: Filters): Group[] {
  const indicators = filters.indicators ?? [];
  const ref = (o: Operand): Ref => {
    const ago = o.ago > 0 ? { ago: o.ago } : {};
    if (o.values !== null && o.values !== undefined) return { kind: 'values', values: o.values };
    if (o.value !== null && o.value !== undefined) return { kind: 'value', value: o.value };
    if (o.field !== null && o.field !== undefined) return { kind: 'field', field: o.field, ...ago };
    if (o.expr !== null && o.expr !== undefined) return { kind: 'expr', text: o.expr };
    const ind = indicators[o.indicator ?? -1];
    return {
      kind: 'indicator',
      id: ind?.id ?? 'sma',
      params: ind?.params ?? {},
      output: o.output ?? '',
      interval: (ind?.interval ?? null) as HigherInterval | null,
      ...ago,
    };
  };
  return (filters.groups ?? []).map((g) => ({
    op: g.op,
    rows: g.rows.map((r) =>
      r.op == null || r.right == null
        ? { left: ref(r.left), op: IS_TRUE, right: { kind: 'value', value: 1 } }
        : { left: ref(r.left), op: r.op, right: ref(r.right) },
    ),
  }));
}

/** The draft with every expression's `$name`s written out (a rule stores the full text, so a
 * later edit of a saved expression changes no rule); an error names the text that is wrong. */
export async function withSavedWrittenOut(
  groups: readonly Group[],
  interval: Interval,
): Promise<Group[]> {
  const side = async (ref: Ref): Promise<Ref> =>
    ref.kind === 'expr' ? { kind: 'expr', text: await writtenOut(ref.text, interval) } : ref;
  return Promise.all(
    groups.map(async (g) => ({
      ...g,
      rows: await Promise.all(
        g.rows.map(async (r) => ({ ...r, left: await side(r.left), right: await side(r.right) })),
      ),
    })),
  );
}
