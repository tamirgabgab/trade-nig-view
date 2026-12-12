import type { SymbolInfo } from './market.ts';
import { hasMinuteBars, isPair, pairName, parsePair } from './synthetic.ts';

const info = (symbol: string, display = symbol, type = 'stock'): SymbolInfo => ({
  symbol,
  display,
  name: symbol,
  type,
  group: 'G',
  exchange: 'X',
  hasVolume: true,
  decimals: 2,
  currency: 'USD',
  timezone: 'America/New_York',
  sessionStart: null,
  cashHours: null,
  fridayHours: null,
  hasSeconds: false,
  hasExtendedHours: false,
  sector: null,
  industry: null,
  about: null,
});

const SYMBOLS = [
  info('AAPL'),
  info('SPY'),
  info('BRK-B'),
  info('BTC-USD'),
  info('^GSPC', 'SPX', 'index'),
  info('SYN:WALK1', 'SYN:WALK1', 'synthetic'),
];

describe('parsePair (LP7)', () => {
  it('reads A/B as a ratio and A-B as a spread, by ticker or display name', () => {
    expect(parsePair('aapl/spy', SYMBOLS)).toMatchObject({
      a: { symbol: 'AAPL' },
      b: { symbol: 'SPY' },
      op: 'ratio',
    });
    expect(parsePair(' AAPL-SPX ', SYMBOLS)).toMatchObject({
      a: { symbol: 'AAPL' },
      b: { symbol: '^GSPC' },
      op: 'spread',
    });
  });

  it('lets an exact ticker win, and splits a dash where both sides exist', () => {
    expect(parsePair('BRK-B', SYMBOLS)).toBeNull();
    expect(parsePair('BTC-USD', SYMBOLS)).toBeNull();
    expect(parsePair('BRK-B-SPY', SYMBOLS)).toMatchObject({
      a: { symbol: 'BRK-B' },
      b: { symbol: 'SPY' },
    });
    expect(parsePair('BTC-USD/AAPL', SYMBOLS)).toMatchObject({ a: { symbol: 'BTC-USD' } });
  });

  it('is no pair for an unknown, a synthetic or the same symbol twice', () => {
    expect(parsePair('AAPL/NOPE', SYMBOLS)).toBeNull();
    expect(parsePair('AAPL/SYN:WALK1', SYMBOLS)).toBeNull();
    expect(parsePair('AAPL/AAPL', SYMBOLS)).toBeNull();
    expect(parsePair('', SYMBOLS)).toBeNull();
  });

  it('names a pair as the backend does, and knows its minute bars', () => {
    expect(pairName('AAPL', 'SPY', 'ratio')).toBe('AAPL_SPY');
    expect(pairName('AAPL', 'SPY', 'spread')).toBe('AAPL-SPY');
    const pair = { ...info('SYN:AAPL_SPY', 'AAPL/SPY', 'synthetic'), legs: ['AAPL', 'SPY'] };
    expect([isPair(pair), hasMinuteBars(pair)]).toEqual([true, true]);
    const walk = info('SYN:WALK1', 'SYN:WALK1', 'synthetic');
    expect([isPair(walk), hasMinuteBars(walk), hasMinuteBars(info('AAPL'))]).toEqual([
      false,
      false,
      true,
    ]);
  });
});
