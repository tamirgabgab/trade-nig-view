import { IS_TRUE } from '../components/ruleDraft.ts';
import { jsonResponse, stubApi } from '../test/render.tsx';
import { fromFilters, toFilters, withSavedWrittenOut, type Group } from './screenDraft.ts';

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
