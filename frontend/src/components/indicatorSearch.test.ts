import { parseIndicatorList } from '../api/indicators.ts';
import { INDICATORS } from '../test/render.tsx';
import { categories, opensIndicators, searchIndicators } from './indicatorSearch.ts';

const SPECS = parseIndicatorList(INDICATORS);

function ids(query: string): string[] {
  return searchIndicators(SPECS, query).flatMap((g) => g.indicators.map((s) => s.id));
}

describe('searchIndicators', () => {
  it('lists everything by category, sorted by name, for an empty query', () => {
    const groups = searchIndicators(SPECS, '  ');
    expect(groups.map((g) => g.label)).toEqual(['Moving averages']);
    expect(ids('')).toEqual(['ema', 'sma', 'smma', 'wma']);
  });

  it('puts the exact short name first, then prefixes and words', () => {
    expect(ids('sma')).toEqual(['sma']);
    expect(ids('smoothed')).toEqual(['smma']);
    expect(ids('EXP')).toEqual(['ema']);
    expect(ids('moving')).toEqual(['ema', 'sma', 'smma', 'wma']);
    expect(ids('weighted')).toEqual(['wma']);
    expect(ids('zzz')).toEqual([]);
  });

  it('lists the group with the best match first', () => {
    const [ema] = SPECS;
    if (ema === undefined) throw new Error('fixture');
    const rsi = {
      ...ema,
      id: 'rsi',
      shortName: 'RSI',
      name: 'Relative Strength Index',
      category: 'oscillators' as const,
      categoryLabel: 'Oscillators',
      description: '',
    };
    const groups = searchIndicators([{ ...ema, description: 'Recursive average' }, rsi], 'rsi');
    expect(groups.map((g) => g.label)).toEqual(['Oscillators', 'Moving averages']);
  });
});

describe('dialog sections', () => {
  const [ema] = SPECS;
  if (ema === undefined) throw new Error('fixture');
  const rsi = {
    ...ema,
    id: 'rsi',
    shortName: 'RSI',
    name: 'Relative Strength Index',
    category: 'oscillators' as const,
    categoryLabel: 'Oscillators',
  };
  const all = [...SPECS, rsi];
  const picks = { favourites: ['rsi', 'sma'], recent: ['wma', 'gone', 'rsi'] };
  const section = (s: string, q = '') =>
    searchIndicators(all, q, s, picks).map((g) => [g.label, g.indicators.map((i) => i.id)]);

  it('counts the categories in the order they first appear', () => {
    expect(categories(all)).toEqual([
      { id: 'moving_averages', label: 'Moving averages', count: 4 },
      { id: 'oscillators', label: 'Oscillators', count: 1 },
    ]);
  });

  it('lists one category, the favourites, or the recently added in their order', () => {
    expect(section('oscillators')).toEqual([['Oscillators', ['rsi']]]);
    expect(section('favourites')).toEqual([['Favourites', ['rsi', 'sma']]]);
    expect(section('recent')).toEqual([['Recently used', ['wma', 'rsi']]]);
    expect(section('recent', 'rsi')).toEqual([['Recently used', ['rsi']]]);
    expect(section('recent', 'zzz')).toEqual([]);
  });
});

describe('opensIndicators', () => {
  function key(init: KeyboardEventInit, target?: HTMLElement): KeyboardEvent {
    const event = new KeyboardEvent('keydown', { ...init, bubbles: true, cancelable: true });
    if (target !== undefined) Object.defineProperty(event, 'target', { value: target });
    return event;
  }

  it('opens on a plain slash outside text fields', () => {
    expect(opensIndicators(key({ key: '/' }, document.body))).toBe(true);
    expect(opensIndicators(key({ key: '/', ctrlKey: true }))).toBe(false);
    expect(opensIndicators(key({ key: 'a' }))).toBe(false);
    expect(opensIndicators(key({ key: '/' }, document.createElement('input')))).toBe(false);
    expect(opensIndicators(key({ key: '/' }, document.createElement('select')))).toBe(false);
  });
});
