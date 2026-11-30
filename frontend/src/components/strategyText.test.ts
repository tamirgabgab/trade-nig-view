import { barsText } from './strategyText.ts';

describe('barsText', () => {
  it('gives the span of the bars and their source', () => {
    const open = Date.UTC(2026, 10, 24, 14, 30) / 1000;
    expect(barsText([open, open + 86_400], 'alpaca')).toBe(
      ' from 2026-11-24 to 2026-11-25 (Alpaca SIP)',
    );
    expect(barsText(['2016-01-04'], 'tiingo')).toBe(' from 2016-01-04 to 2016-01-04 (tiingo)');
    expect(barsText([], '')).toBe('');
  });
});
