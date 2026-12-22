import { IS_TRUE, type Row } from '../components/ruleDraft.ts';
import { jsonResponse, stubApi } from '../test/render.tsx';
import {
  fromFilters,
  joinedBy,
  mostScore,
  toFilters,
  withoutRow,
  withSavedWrittenOut,
  type Group,
} from './screenDraft.ts';

const GROUPS: Group[] = [
  {
    op: 'and',
    rows: [
      {
        left: { kind: 'expr', text: 'close > sma(20)' },
        op: IS_TRUE,
        right: { kind: 'value', value: 1 },
      },
      {
        left: { kind: 'expr', text: 'mean(rsi(14), 50)' },
        op: 'gt',
        right: { kind: 'value', value: 60 },
      },
    ],
  },
];

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('screenDraft with gates and a band (LK7)', () => {
  const row = (value: number, more: Partial<Row> = {}): Row => ({
    left: { kind: 'field', field: 'price' },
    op: 'lt',
    right: { kind: 'value', value },
    ...more,
  });

  it('sends what each kind of group takes, and reads it back', () => {
    const groups: Group[] = [
      { op: 'at_least', k: 2, rows: [row(30, { until: 35 }), row(5), row(9)] },
      { op: 'score', threshold: 1.5, rows: [row(30, { weight: 2 }), row(5)] },
    ];
    const filters = toFilters(groups);
    expect(
      filters.groups?.map(({ rows, ...g }) => [g, rows.map((r) => [r.until, r.weight])]),
    ).toEqual([
      [
        { op: 'at_least', k: 2 },
        [
          [35, undefined],
          [undefined, undefined],
          [undefined, undefined],
        ],
      ],
      [
        { op: 'score', threshold: 1.5 },
        [
          [undefined, 2],
          [undefined, undefined],
        ],
      ],
    ]);
    expect(fromFilters(filters)).toEqual(groups);
  });

  it('leaves out what the group or the row no longer takes', () => {
    const [group] =
      toFilters([
        {
          op: 'or',
          k: 2,
          threshold: 3,
          rows: [row(30, { weight: 2 }), row(4, { op: 'eq', until: 5 })],
        },
      ]).groups ?? [];
    expect(Object.keys(group ?? {})).toEqual(['op', 'rows']);
    expect(group?.rows.map((r) => Object.keys(r))).toEqual([
      ['left', 'op', 'right'],
      ['left', 'op', 'right'],
    ]);
  });

  it('starts a gate at every row but one, and never asks for more rows than are left', () => {
    const three: Group = { op: 'and', rows: [row(1), row(2), row(3)] };
    expect(joinedBy(three, 'at_least').k).toBe(2);
    expect(joinedBy(three, 'score').threshold).toBe(2);
    expect(joinedBy({ op: 'and', rows: [row(1)] }, 'at_least').k).toBe(1);
    const all: Group = { ...three, op: 'at_least', k: 3 };
    expect(withoutRow(all, 0)).toEqual({ op: 'at_least', k: 2, rows: [row(2), row(3)] });
    expect(withoutRow({ op: 'and', rows: [row(1)] }, 0)).toBeNull();
    expect(
      mostScore({ op: 'score', rows: [row(1, { weight: 2 }), row(2, { weight: -1 }), row(3)] }),
    ).toBe(3);
  });
});

describe('screenDraft with expressions (NT3)', () => {
  it('sends a true/false row without an operator or a right side, and reads it back', () => {
    const filters = toFilters(GROUPS);
    expect(filters.groups).toEqual([
      {
        op: 'and',
        rows: [
          { left: { expr: 'close > sma(20)', ago: 0 } },
          { left: { expr: 'mean(rsi(14), 50)', ago: 0 }, op: 'gt', right: { value: 60, ago: 0 } },
        ],
      },
    ]);
    expect(fromFilters(filters)).toEqual(GROUPS);
  });

  it('writes a saved expression out, and names the text it cannot', async () => {
    stubApi({
      '/api/expressions/check': (_url, init) => {
        const { text } = JSON.parse(init?.body as string) as { text: string };
        return jsonResponse(
          text === '$trend'
            ? { ok: true, text: 'sma(20) > sma(50)', kind: 'bool' }
            : { ok: false, column: 1, message: 'no saved expression $nope' },
        );
      },
    });
    const one = (text: string): Group[] => [
      {
        op: 'and',
        rows: [{ left: { kind: 'expr', text }, op: IS_TRUE, right: { kind: 'value', value: 1 } }],
      },
    ];
    const written = await withSavedWrittenOut(one('$trend'), '1D');
    expect(written[0]?.rows[0]?.left).toEqual({ kind: 'expr', text: 'sma(20) > sma(50)' });
    await expect(withSavedWrittenOut(one('$nope'), '1D')).rejects.toThrow(
      '$nope (column 1): no saved expression $nope',
    );
  });
});
