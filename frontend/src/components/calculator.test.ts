import { parseSymbols } from '../api/market.ts';
import { SYMBOLS } from '../test/render.tsx';
import { NoResult, parseCalculation, symbolWords, workOut, type Amount } from './calculator.ts';

const listed = (symbol: string, extra: object = {}) => ({
  ...SYMBOLS[1],
  symbol,
  display: symbol,
  ...extra,
});
const WORDS = symbolWords(
  parseSymbols([
    ...SYMBOLS,
    listed('BRK-B'),
    listed('BTC-USD', { display: 'BTC' }),
    listed('T'),
    listed('KSM-F74.TA'),
    listed('ILS=X', { display: 'USDILS' }),
    // Saved pairs: their names are sums of their own.
    listed('SYN:AAPL-TSLA', { display: 'AAPL-TSLA', type: 'synthetic', legs: ['AAPL', 'TSLA'] }),
    listed('SYN:TSLA_AAPL', { display: 'TSLA/AAPL', type: 'synthetic', legs: ['TSLA', 'AAPL'] }),
  ]),
);
const PRICES: Record<string, Amount> = {
  AAPL: { value: 23.56, currency: 'USD' },
  TSLA: { value: 400, currency: 'USD' },
  T: { value: 20, currency: 'USD' },
  'BRK-B': { value: 500, currency: 'USD' },
  'BTC-USD': { value: 90_000, currency: 'USD' },
  'KSM-F74.TA': { value: 37, currency: 'ILS' },
  '^GSPC': { value: 6900, currency: null },
  'ILS=X': { value: 3.7, currency: null },
};
const read = (text: string) => parseCalculation(text, WORDS);
function answer(text: string): Amount {
  const calculation = read(text);
  if (calculation === null) throw new Error(`not a calculation: ${text}`);
  return workOut(
    calculation,
    (symbol) => PRICES[symbol] ?? { value: Number.NaN, currency: null },
    () => 4,
  );
}

describe('the calculator (WV3)', () => {
  it.each([
    ['23.56*100', 2356],
    ['1 + 2 * 3', 7],
    ['(1 + 2) * 3', 9],
    ['10 - 4 - 3', 3],
    ['100 / 5 / 2', 10],
    ['2^3^2', 512],
    ['-2^2', -4],
    ['2^-1', 0.5],
    ['2*-3', -6],
    ['1,234,567.5 + .5', 1_234_568],
    ['12 × 3 ÷ 4 − 1', 8],
    ['1/300', 1 / 300],
    ['7 * 6 =', 42],
    // Percents: of a number, and on one.
    ['15% of 2400', 360],
    ['2400 * 15%', 360],
    ['100 + 10%', 110],
    ['200 - 10% - 10%', 162],
    ['100 + -10%', 90],
    ['15% of (2,000 + 400) + 40', 400],
    ['100 + 10% * 50', 105],
    // An index and an exchange rate are plain numbers.
    ['spx/100', 69],
    ['^gspc / 100', 69],
    ['100*ils=x', 370],
    ['5000$/tsla', 12.5],
    ['8000₪/tsla', 5],
  ])('%s is %d', (text, value) => {
    const got = answer(text);
    expect(got.value).toBeCloseTo(value, 9);
    expect(got.currency).toBeNull();
  });

  it.each([
    ['aapl*100', 2356, 'USD'],
    ['100 * AAPL + 5%', 2473.8, 'USD'],
    ['aapl+1', 24.56, 'USD'],
    ['aapl-tsla', -376.44, 'USD'],
    ['brk-b*2', 1000, 'USD'],
    ['btc-usd/2', 45_000, 'USD'],
    ['btc/2', 45_000, 'USD'],
    ['t*2', 40, 'USD'],
    ['ksm-f74.ta*10', 370, 'ILS'],
    ['500$ in ₪', 2000, 'ILS'],
    ['$500 to ils', 2000, 'ILS'],
    ['500 usd in nis', 2000, 'ILS'],
    ['aapl in ₪', 94.24, 'ILS'],
    ['1,000₪ in $', 250, 'USD'],
    ['(100 + 50)$ in ₪', 600, 'ILS'],
    ['500$ in $', 500, 'USD'],
    ['aapl*10 + 400₪ in $', 335.6, 'USD'],
    ['-$5 * 2', -10, 'USD'],
  ])('%s is %d %s', (text, value, currency) => {
    const got = answer(text);
    expect(got.value).toBeCloseTo(value, 9);
    expect(got.currency).toBe(currency);
  });

  it.each([
    'aapl', // a ticker: Enter charts it
    'brk-b',
    '^gspc',
    'ils=x',
    '42',
    '-5',
    '50%',
    '500$',
    '(5)',
    'aapl*', // not finished
    '15% of',
    '(1+2',
    '1+2)',
    '500$ in',
    'nflx*3', // not a listed symbol
    'tsl*3',
    '1,23*2',
    '3 of 5',
    '10 % 3',
    'log-normal',
    'chart type: heikin-ashi',
    '',
    'alert(1)*2', // a text is never run
    '1;2+3',
    '[1]*2',
    '`1`+2',
    'constructor*2',
    `${'1+'.repeat(200)}1`,
  ])('%s is a search', (text) => {
    expect(read(text)).toBeNull();
  });

  it('reads the two symbols of a saved pair, not the pair', () => {
    expect(answer('10*aapl-tsla')).toEqual({ value: 10 * 23.56 - 400, currency: 'USD' });
    expect(answer('2*tsla/aapl')).toEqual({ value: (2 * 400) / 23.56, currency: null });
  });

  it('a sum that is nothing is 0, and a small one is itself (WV9)', () => {
    for (const text of ['0.1+0.2-0.3', '100*1.1-110', '1.10-1.00-0.10', '-0.3+0.1+0.2'])
      expect(answer(text).value).toBe(0);
    expect(answer('1.000001-1').value).toBeCloseTo(1e-6, 12);
    expect(answer('0.000001*3').value).toBeCloseTo(3e-6, 12);
    expect(answer('1000000000001-1000000000000').value).toBe(1);
  });

  it('says why there is no result', () => {
    const why = (text: string) => {
      try {
        answer(text);
      } catch (e) {
        if (e instanceof NoResult) return e.message;
        throw e;
      }
      return null;
    };
    expect(why('1/0')).toMatch(/division by zero/);
    expect(why('0/0')).toMatch(/division by zero/);
    expect(why('9^9^9')).toMatch(/too large/);
    expect(why('100 in ₪')).toMatch(/Say what the amount is in/);
    expect(why('100$ + 100₪')).toBe('$ and ₪ together: add “in $” or “in ₪”.');
    expect(why('aapl*tsla')).toMatch(/An amount times an amount/);
    expect(why('5/aapl')).toMatch(/not divided by an amount/);
    expect(why('aapl^2')).toMatch(/plain numbers/);
  });

  it('asks for the rate only where two currencies meet', () => {
    const rate = vi.fn(() => 4);
    const work = (text: string) => {
      const c = read(text);
      if (c !== null) workOut(c, (s) => PRICES[s] ?? { value: 1, currency: null }, rate);
    };
    for (const text of ['aapl*100', '5$ + 3$', '500$ in $', '15% of 2400']) work(text);
    expect(rate).not.toHaveBeenCalled();
    work('aapl in ₪');
    expect(rate).toHaveBeenCalledOnce();
    expect(read('aapl*2 + aapl + tsla')?.symbols).toEqual(['AAPL', 'TSLA']);
  });

  it('agrees with the tree a random text was written from', () => {
    // Its own golden model: the value is worked out while the text is written, bracketed whole.
    let seed = 20261225;
    const next = (n: number) => {
      seed = (seed * 1_103_515_245 + 12_345) % 2_147_483_648;
      return seed % n;
    };
    const written = (depth: number): [string, number] => {
      if (depth === 0) {
        const n = next(900) + 1;
        return next(2) === 0 ? [String(n), n] : [`${String(n)}.25`, n + 0.25];
      }
      const [a, x] = written(depth - 1);
      const [b, y] = written(next(depth));
      const pad = next(2) === 0 ? ' ' : '';
      switch (next(5)) {
        case 0:
          return [`(${a}${pad}+${pad}${b})`, x + y];
        case 1:
          return [`(${a}${pad}-${pad}${b})`, x - y];
        case 2:
          return [`(${a}${pad}*${pad}${b})`, x * y];
        case 3:
          return [`(${a}% of ${b})`, (x / 100) * y];
        default:
          return [`(${a}${pad}+${pad}${b}%)`, x * (1 + y / 100)];
      }
    };
    for (let i = 0; i < 500; i += 1) {
      const [text, value] = written(1 + next(4));
      if (text.length > 200) continue;
      expect(Math.abs(answer(text).value - value)).toBeLessThanOrEqual(
        1e-9 * Math.max(1, Math.abs(value)),
      );
    }
  });
});
