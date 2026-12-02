import { barsText } from './strategyText.ts';

describe('barsText', () => {
  it('gives the span of the bars and their source', () => {
    const open = Date.UTC(2026, 10, 24, 14, 30) / 1000;
    expect(barsText([open, open + 86_400], 'alpaca')).toBe(
      ' from 24/11/2026 to 25/11/2026 (Alpaca SIP)',
    );
    expect(barsText([open], 'alpaca', 'crypto')).toContain('(Alpaca crypto)'); // a coin's (E5)
    expect(barsText(['04/01/2016'], 'tiingo')).toBe(' from 04/01/2016 to 04/01/2016 (tiingo)');
    expect(barsText([], '')).toBe('');
  });
});
