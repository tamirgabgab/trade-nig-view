import { barsText, entryText, exitPlanText } from './strategyText.ts';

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

describe('entryText', () => {
  it('says nothing of a market entry, the default', () => {
    expect(entryText(undefined)).toBeNull();
    expect(entryText({ kind: 'market', time_in_force: 'day' })).toBeNull();
  });

  it('says a priced entry: its kind, offset, limit and time in force', () => {
    expect(
      entryText({
        kind: 'stop_limit',
        offset: { kind: 'atr', value: 1 },
        limit: { kind: 'percent', value: 0.5 },
        time_in_force: 'bars',
        bars: 3,
      }),
    ).toBe(
      'a stop-limit order, 1 × ATR(14) away from the signal bar’s close, its limit 0.5 % beyond, valid for 3 bars',
    );
    expect(
      entryText({ kind: 'limit', offset: { kind: 'percent', value: 2 }, time_in_force: 'gtc' }),
    ).toBe('a limit order, 2 % away from the signal bar’s close, valid until cancelled');
  });
});

describe('exitPlanText', () => {
  it('says a scale out and a break-even', () => {
    expect(
      exitPlanText({
        on_opposite: true,
        atr_length: 14,
        target: { kind: 'atr', value: 2 },
        second_target: { kind: 'atr', value: 4 },
        first_share: 50,
        break_even: { kind: 'atr', value: 1 },
      }),
    ).toEqual([
      'closes 50% at the target and the rest at 4 × ATR(14)',
      'moves the stop to the entry after 1 × ATR(14)',
    ]);
    expect(exitPlanText(undefined)).toEqual([]);
  });
});
