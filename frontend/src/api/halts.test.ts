import { parseHalts } from './halts.ts';

const halt = (symbol: string, end: number | null) => ({
  symbol,
  kind: 'halt',
  reason: 'News pending',
  start: 1_795_532_607,
  end,
});

describe('parseHalts', () => {
  it('keeps the newest halt of each symbol, in the order they began', () => {
    const got = parseHalts({
      state: 'live',
      detail: '',
      delay_s: 900,
      halts: [halt('AAPL', 1_795_532_910), halt('MSFT', null), halt('AAPL', null)],
    });
    expect(got.state).toBe('live');
    expect(got.delayS).toBe(900);
    expect([...got.bySymbol.keys()]).toEqual(['AAPL', 'MSFT']);
    expect(got.bySymbol.get('AAPL')?.end).toBeNull();
  });

  it.each([
    ['an unknown state', { state: 'odd', detail: '', delay_s: 0, halts: [] }],
    ['no delay', { state: 'off', detail: '', halts: [] }],
    [
      'a halt of no kind',
      { state: 'off', detail: '', delay_s: 0, halts: [{ ...halt('A', null), kind: 'x' }] },
    ],
    [
      'a text start',
      { state: 'off', detail: '', delay_s: 0, halts: [{ ...halt('A', null), start: '1' }] },
    ],
    ['not an object', []],
  ])('rejects %s', (_, body) => {
    expect(() => parseHalts(body)).toThrow('Unexpected /api/halts response');
  });
});
