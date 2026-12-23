import { describe, expect, it } from 'vitest';

import type { Ticket } from '../api/agents.ts';
import { setSymbolNames } from '../components/symbolName.ts';
import {
  actionWord,
  factText,
  filledText,
  badgeText,
  keyLine,
  listLine,
  shekels,
  signedPercent,
  summaryLine,
} from './ticketText.ts';

const BASE: Ticket = {
  symbol: 'AAPL',
  name: 'Apple',
  action: 'buy',
  side: 1,
  reason: '',
  time: '2026-11-27',
  close: 200,
  in_sample: false,
  provisional: false,
  order: null,
  reference: null,
  exits: null,
  size: null,
  unsized: false,
  held: null,
  forecast: null,
  expected_value: null,
  regime: null,
  volatility_percentile: null,
  news: null,
  evidence: null,
};

const ORDER = {
  kind: 'limit' as const,
  price: 190,
  limit: null,
  time_in_force: 'gtc' as const,
  bars: null,
  placed: '2026-11-27',
  waiting: false,
};

const EXITS = {
  stop: 180,
  target: 220,
  second_target: null,
  first_share: null,
  trailing: null,
  break_even: null,
  time_stop_bars: null,
};

const LIMIT_BUY: Ticket = {
  ...BASE,
  order: ORDER,
  reference: 190,
  exits: EXITS,
  size: { capital: 20_000, units: 105, value: 19_950, risk: 1_050 },
};

const day = (t: string | number) => String(t);

describe('ticketText', () => {
  it('says a limit buy in one sentence, its exits, risk and validity under it', () => {
    expect(keyLine(LIMIT_BUY)).toBe('Buy 105 AAPL at 190.00 or lower');
    expect(summaryLine(LIMIT_BUY)).toBe(
      'Stop 180.00 · target 220.00 · $1,050.00 at risk · valid until cancelled',
    );
    expect(badgeText(LIMIT_BUY)).toBe('Buy · limit');
    expect(listLine(LIMIT_BUY, day)).toBe('Limit 190.00 · stop 180.00 · 105 shares');
  });

  it('a short stop entry fills at its stop or lower', () => {
    const t: Ticket = {
      ...LIMIT_BUY,
      action: 'sell_short',
      side: -1,
      order: { ...ORDER, kind: 'stop', price: 195 },
    };
    expect(keyLine(t)).toBe('Sell short 105 AAPL from a stop at 195.00 (or lower)');
  });

  it('a market entry fills at the next open; a fractional (crypto) size keeps 4 digits', () => {
    const t: Ticket = {
      ...LIMIT_BUY,
      symbol: 'BTC-USD',
      order: { ...ORDER, kind: 'market', price: null, time_in_force: null },
      size: { capital: 20_000, units: 0.012345, value: 100, risk: null },
    };
    expect(keyLine(t)).toBe('Buy 0.01235 BTC-USD at the next open');
    setSymbolNames([{ symbol: 'BTC-USD', display: 'BTC' }]);
    expect(keyLine(t)).toBe('Buy 0.01235 BTC at the next open');
    expect(summaryLine(t)).toBe('Stop 180.00 · target 220.00');
  });

  it('a reversal closes what is held first', () => {
    const t: Ticket = {
      ...LIMIT_BUY,
      action: 'reverse',
      side: -1,
      order: { ...ORDER, kind: 'market', price: null, time_in_force: null },
      held: { side: 'long', entry_time: '2026-11-02', entry_price: 180, bars: 18, change: 0.1 },
    };
    expect(keyLine(t)).toBe(
      'Close the long AAPL at the next open, then sell short 105 AAPL at the next open',
    );
    expect(listLine(t, day)).toBe('Market · stop 180.00 · 105 shares · closes the long first');
  });

  it('a close and a hold', () => {
    const held = {
      side: 'long' as const,
      entry_time: '2026-11-02',
      entry_price: 180,
      bars: 18,
      change: 0.1,
    };
    const close: Ticket = {
      ...BASE,
      action: 'close',
      side: 0,
      reason: 'time',
      order: { ...ORDER, kind: 'market', price: null, time_in_force: null },
      held,
    };
    expect(keyLine(close)).toBe('Close the long AAPL at the next open');
    expect(summaryLine(close)).toBe('Its time stop');
    expect(listLine(close, day)).toBe('Market at the next open · its time stop');
    const hold: Ticket = { ...BASE, action: 'hold', held, exits: EXITS };
    expect(keyLine(hold)).toBe('Hold the long AAPL');
    expect(listLine(hold, day)).toBe('Long since 2026-11-02 · stop 180.00');
  });

  it('an entry with no size names every cause the engine has', () => {
    const line = summaryLine({ ...BASE, unsized: true });
    for (const cause of [
      'buys no unit',
      'volatility forecast',
      'VaR cap',
      'stop for a size by risk',
    ])
      expect(line).toContain(cause);
  });

  it('an order resting since an earlier close is waiting', () => {
    expect(actionWord(LIMIT_BUY)).toBe('Buy');
    expect(actionWord({ ...LIMIT_BUY, order: { ...ORDER, waiting: true } })).toBe('Waiting');
  });

  it('signs a percent; none is a dash', () => {
    expect(signedPercent(0.6234)).toBe('+0.62%');
    expect(signedPercent(-1.5)).toBe('−1.50%');
    expect(signedPercent(null)).toBe('—');
  });
});

describe('shekels (AG2)', () => {
  it('writes shekels to the agora, signed on request, never "−₪0.00"', () => {
    expect(shekels(103_250.4)).toBe('₪103,250.40');
    expect(shekels(1_200, true)).toBe('+₪1,200.00');
    expect(shekels(-350.6, true)).toBe('−₪350.60');
    expect(shekels(-0.4, true)).toBe('−₪0.40');
    expect(shekels(-0.004, true)).toBe('₪0.00');
  });
});

describe('the Why filled from the card (AG7)', () => {
  it('shows each fact as its row does', () => {
    expect(factText('stop', 220)).toBe('220.00');
    expect(factText('capital', 20_000)).toBe('$20,000.00');
    expect(factText('units', 40)).toBe('40 shares');
    expect(factText('units', 0.012345)).toBe('0.01235 units'); // a crypto's: 4 significant digits
    expect(factText('p_up', 57.3)).toBe('57.30%');
    expect(factText('expected_value', 0.31)).toBe('+0.31%');
    expect(factText('deflated_sharpe', 0.814)).toBe('0.81');
    expect(factText('calibration_brier', 0.2412)).toBe('0.241');
    expect(factText('regime', 'reversion')).toBe('mean-reverting');
    expect(factText('order_kind', 'limit_on_open')).toBe('limit on the open');
    expect(factText('in_sample', false)).toBe('no');
    expect(factText('trials', 1800)).toBe('1,800');
  });

  it('fills every placeholder and leaves an unknown one as it was', () => {
    expect(filledText('Up {p_up}; {nope}', { p_up: 57.3 })).toBe('Up 57.30%; {nope}');
  });
});
