import { DEFAULT_VIEW } from '../api/watchlists.ts';
import { nextSort } from './columns.ts';
import { fieldsOf, sortedSymbols, toggled } from './watchlistColumns.ts';

describe('watchlistColumns (XY4)', () => {
  it('shows or hides a column in the fixed order, and a hidden sort column unsorts', () => {
    const atr = toggled(DEFAULT_VIEW, 'atr_pct');
    expect(atr.columns).toEqual(['spark', 'last', 'chg', 'chg_pct', 'atr_pct']);
    const both = toggled({ ...atr, sort: { column: 'atr_pct', descending: true } }, 'gap_pct');
    expect(both.columns).toEqual(['spark', 'last', 'chg', 'chg_pct', 'gap_pct', 'atr_pct']);
    expect(both.sort).toEqual({ column: 'atr_pct', descending: true });
    expect(toggled(both, 'atr_pct')).toEqual({
      columns: ['spark', 'last', 'chg', 'chg_pct', 'gap_pct'],
      sort: null,
    });
    expect(toggled(DEFAULT_VIEW, 'last').columns).toEqual(['spark', 'chg', 'chg_pct']);
  });

  it('asks for the screener fields only', () => {
    expect(fieldsOf(DEFAULT_VIEW.columns)).toEqual([]);
    expect(fieldsOf(['last', 'regime', 'chg', 'atr_pct'])).toEqual(['regime', 'atr_pct']);
  });

  it('sorts up, then down, then back to the list', () => {
    const up = nextSort<'atr_pct' | 'symbol'>(null, 'atr_pct');
    expect(up).toEqual({ column: 'atr_pct', descending: false });
    const down = nextSort(up, 'atr_pct');
    expect(down).toEqual({ column: 'atr_pct', descending: true });
    expect(nextSort(down, 'atr_pct')).toBeNull();
    expect(nextSort(down, 'symbol')).toEqual({ column: 'symbol', descending: false });
  });

  it('puts an empty value last either way, and keeps the order without a sort', () => {
    const values: Record<string, number | string | null | undefined> = {
      A: 3,
      B: null,
      C: 1,
      D: undefined,
      E: 2,
    };
    const of = (s: string) => values[s];
    const list = ['A', 'B', 'C', 'D', 'E'];
    expect(sortedSymbols(list, null, of)).toBe(list);
    expect(sortedSymbols(list, { column: 'atr_pct', descending: false }, of)).toEqual([
      'C',
      'E',
      'A',
      'B',
      'D',
    ]);
    expect(sortedSymbols(list, { column: 'atr_pct', descending: true }, of)).toEqual([
      'A',
      'E',
      'C',
      'B',
      'D',
    ]);
    const names = { A: 'trend', B: 'random', C: null };
    expect(
      sortedSymbols(['A', 'B', 'C'], { column: 'regime', descending: false }, (s) =>
        s in names ? names[s as keyof typeof names] : null,
      ),
    ).toEqual(['B', 'A', 'C']);
  });
});
