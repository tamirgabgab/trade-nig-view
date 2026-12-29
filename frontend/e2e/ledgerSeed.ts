import type { Page } from '@playwright/test';

/** A broker's CSV as an Israeli bank exports it: Hebrew headers and kinds, a total with a comma. */
export const LEDGER_CSV =
  'תאריך,סוג פעולה,נייר,כמות,סכום,עמלה,מטבע\n' +
  '05/01/2026,קנייה,AAPL,10,"1,000.00",5,$\n' +
  '06/01/2026,קנייה,AAPL,5,600,0,$\n' +
  '07/01/2026,העברה פנימית,,1,1,0,$\n';

/** An account with a deposit, two buys and a sell (XY12) and a holding with no bars (XY13), through
 *  the API: its id. */
export async function seedLedger(page: Page): Promise<number> {
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Brokerage', currency: 'ILS', kind: 'brokerage' },
  });
  const id = ((await made.json()) as { id: number }).id;
  const rows = [
    { kind: 'deposit', currency: 'USD', amount: 5000, day: '2026-01-02' },
    {
      kind: 'buy',
      currency: 'USD',
      symbol: 'AAPL',
      units: 10,
      price: 100,
      fee: 5,
      day: '2026-01-05',
    },
    { kind: 'buy', currency: 'USD', symbol: 'AAPL', units: 5, price: 120, day: '2026-01-06' },
    {
      kind: 'sell',
      currency: 'USD',
      symbol: 'AAPL',
      units: 12,
      price: 130,
      fee: 3,
      day: '2026-01-07',
    },
    {
      kind: 'opening_lot',
      currency: 'ILS',
      symbol: 'TEVA.TA',
      units: 50,
      amount: 3000,
      day: '2025-03-02',
    },
    // XY13: a holding with no bars, valued by the prices typed for it.
    {
      kind: 'opening_lot',
      currency: 'ILS',
      symbol: 'NOBARS.TA',
      units: 10,
      amount: 1000,
      day: '2025-03-02',
    },
  ];
  for (const row of rows) {
    await page.request.post('/api/ledger/transactions', { data: { account_id: id, ...row } });
  }
  return id;
}

/** Today in Israel (YYYY-MM-DD), as the backend dates a thesis and a rule. */
export const israelToday = () =>
  new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Jerusalem' });

/** This tax year: Israel's, two hours ahead of UTC on 31 December, as the backend counts it. */
export const taxYear = () => new Date(Date.now() + 2 * 3_600_000).getUTCFullYear();

/** A gain made this year in the seeded account, and a share far below its cost: the year-end list
 *  then has a line (RM2). A page already open reads the ledger again at its next change. */
export async function seedYearEnd(page: Page, account_id: number): Promise<void> {
  const year = String(taxYear());
  const usd = { currency: 'USD', day: '2025-01-06' };
  for (const row of [
    { kind: 'deposit', ...usd, amount: 80_000 },
    { kind: 'buy', ...usd, symbol: 'SPY', units: 100, price: 100 },
    { kind: 'buy', ...usd, symbol: 'MSFT', units: 20, price: 1_500 },
    { kind: 'sell', ...usd, symbol: 'SPY', units: 100, price: 300, day: `${year}-01-01` },
  ]) {
    await page.request.post('/api/ledger/transactions', { data: { account_id, ...row } });
  }
}

/** An account abroad, with no Israeli tax withheld, that sold in both half-years of the tax year
 *  before this one, and an Israeli bank with a loss in its first (RM3): their ids. */
export async function seedPapers(page: Page): Promise<{ abroad: number; bank: number }> {
  const open = async (name: string, currency: string) => {
    const made = await page.request.post('/api/ledger/accounts', {
      data: { name, currency, kind: 'brokerage' },
    });
    return ((await made.json()) as { id: number }).id;
  };
  const abroad = await open('Abroad', 'USD');
  const bank = await open('Bank', 'ILS');
  const year = String(taxYear() - 1);
  const usd = { currency: 'USD', day: `${year}-01-06` };
  for (const [account_id, row] of [
    [abroad, { kind: 'deposit', ...usd, amount: 90_000 }],
    [abroad, { kind: 'buy', ...usd, symbol: 'AAPL', units: 100, price: 100 }],
    [abroad, { kind: 'buy', ...usd, symbol: 'MSFT', units: 100, price: 200 }],
    [abroad, { kind: 'buy', ...usd, symbol: 'SPY', units: 100, price: 300 }],
    [
      abroad,
      { kind: 'sell', ...usd, symbol: 'AAPL', units: 100, price: 150, day: `${year}-03-03` },
    ],
    [
      abroad,
      { kind: 'sell', ...usd, symbol: 'MSFT', units: 100, price: 120, day: `${year}-05-05` },
    ],
    [abroad, { kind: 'sell', ...usd, symbol: 'SPY', units: 100, price: 500, day: `${year}-08-04` }],
    // RM11: a dividend taxed abroad, and interest on cash that nobody taxed.
    [
      abroad,
      { kind: 'dividend', ...usd, symbol: 'SPY', amount: 600, tax: 90, day: `${year}-09-15` },
    ],
    [abroad, { kind: 'interest', ...usd, amount: 200, day: `${year}-09-30` }],
    [bank, { kind: 'deposit', ...usd, amount: 20_000 }],
    [bank, { kind: 'buy', ...usd, symbol: 'QQQ', units: 100, price: 100 }],
    [bank, { kind: 'sell', ...usd, symbol: 'QQQ', units: 100, price: 60, day: `${year}-04-07` }],
  ] as const) {
    await page.request.post('/api/ledger/transactions', { data: { account_id, ...row } });
  }
  return { abroad, bank };
}

/** Two years of AAPL, then most of it sold for MSFT (at the test data's closes), a later deposit, and a study fund valued by its
 *  balances (RM7). */
export async function seedDecisions(page: Page): Promise<void> {
  const open = async (name: string, kind: string) => {
    const made = await page.request.post('/api/ledger/accounts', {
      data: { name, currency: 'ILS', kind },
    });
    return ((await made.json()) as { id: number }).id;
  };
  const usd = { account_id: await open('Main', 'brokerage'), currency: 'USD' };
  const fund = { account_id: await open('Study fund', 'study_fund'), currency: 'ILS' };
  for (const row of [
    { ...usd, kind: 'deposit', day: '2023-02-06', amount: 60_000 },
    { ...usd, kind: 'buy', day: '2023-02-06', symbol: 'AAPL', units: 2000, price: 20.57, fee: 9 },
    { ...fund, kind: 'balance', day: '2023-02-06', amount: 50_000 },
    { ...usd, kind: 'dividend', day: '2024-02-15', symbol: 'AAPL', amount: 480, tax: 120 },
    { ...usd, kind: 'sell', day: '2025-04-07', symbol: 'AAPL', units: 1200, price: 23.27, fee: 9 },
    { ...usd, kind: 'buy', day: '2025-04-07', symbol: 'MSFT', units: 60, price: 461.95, fee: 9 },
    { ...usd, kind: 'deposit', day: '2025-06-02', amount: 10_000 },
    { ...fund, kind: 'balance', day: '2025-12-31', amount: 61_000 },
  ]) {
    const saved = await page.request.post('/api/ledger/transactions', { data: row });
    if (!saved.ok()) throw new Error(await saved.text());
  }
}

const closeOf = async (page: Page, symbol: string, day: string) => {
  const asked = `symbol=${symbol}&interval=1D&adjusted=false&end=${day}&limit=1`;
  const got = await page.request.get(`/api/bars?${asked}`);
  return ((await got.json()) as { bars: { close: number }[] }).bars[0]?.close ?? 0;
};

/** A year and a half of switching: every other month one holding is sold at its close and another
 *  is bought with most of the money, eleven sales in all, with two funds (one whose fee is not
 *  known), a dividend, an account fee and a conversion, and a study fund valued by its balances
 *  with no basket (RM8). */
export async function seedSales(page: Page): Promise<void> {
  const open = async (name: string, kind: string) => {
    const made = await page.request.post('/api/ledger/accounts', {
      data: { name, currency: 'ILS', kind },
    });
    return ((await made.json()) as { id: number }).id;
  };
  const usd = { account_id: await open('Main', 'brokerage'), currency: 'USD' };
  const fund = { account_id: await open('Study fund', 'study_fund'), currency: 'ILS' };
  const rows: object[] = [
    { ...usd, kind: 'deposit', day: '2023-02-06', amount: 100_000 },
    { ...fund, kind: 'balance', day: '2023-02-06', amount: 50_000 },
    { ...usd, kind: 'fx', day: '2023-02-07', amount: 1000, to_currency: 'ILS', to_amount: 3400 },
    {
      ...usd,
      currency: 'ILS',
      kind: 'buy',
      day: '2023-02-08',
      symbol: 'HRL-F4.TA',
      units: 1,
      price: 100,
    },
    { ...usd, kind: 'fee', day: '2024-01-15', amount: 30 },
    { ...usd, kind: 'dividend', day: '2024-02-15', symbol: 'SPY', amount: 200, tax: 50 },
  ];
  const buy = async (symbol: string, day: string, dollars: number) => {
    const price = await closeOf(page, symbol, day);
    const units = Math.floor(dollars / price);
    rows.push({ ...usd, kind: 'buy', day, symbol, units, price, fee: 9 });
    return units;
  };
  const first = '2023-02-06';
  const held = [
    { symbol: 'AAPL', units: await buy('AAPL', first, 20_000) },
    { symbol: 'MSFT', units: await buy('MSFT', first, 20_000) },
    { symbol: 'SPY', units: await buy('SPY', first, 20_000) },
  ];
  const waiting = ['NVDA', 'JPM'];
  const days =
    '2023-04-03 2023-06-05 2023-08-07 2023-10-02 2023-12-04 2024-02-05 2024-04-01 2024-06-03 2024-08-05 2024-10-07 2024-12-02';
  for (const day of days.split(' ')) {
    const out = held.shift();
    const next = waiting.shift();
    if (out === undefined || next === undefined) break;
    const price = await closeOf(page, out.symbol, day);
    rows.push({ ...usd, kind: 'sell', day, ...out, price, fee: 9 });
    held.push({ symbol: next, units: await buy(next, day, 0.9 * out.units * price) });
    waiting.push(out.symbol);
  }
  for (const data of rows) {
    const saved = await page.request.post('/api/ledger/transactions', { data });
    if (!saved.ok()) throw new Error(await saved.text());
  }
}

/** A buy at the close of a day of every month for over two years, of three shares in turn, and
 *  nothing sold (RM9): enough on each side of a rule about the month before. */
export async function seedMonthly(page: Page): Promise<number> {
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Main', currency: 'USD', kind: 'brokerage' },
  });
  const account_id = ((await made.json()) as { id: number }).id;
  const usd = { account_id, currency: 'USD' };
  const months = Array.from({ length: 27 }, (_, i) => new Date(Date.UTC(2023, 1 + i, 8)));
  const buys = months.map(async (at, i) => {
    const day = at.toISOString().slice(0, 10);
    const symbol = ['AAPL', 'MSFT', 'NVDA'][i % 3] ?? 'AAPL';
    const price = await closeOf(page, symbol, day);
    return { ...usd, kind: 'buy', day, symbol, units: Math.ceil(2000 / price), price, fee: 2 };
  });
  const rows = [
    { ...usd, kind: 'deposit', day: '2023-02-06', amount: 100_000 },
    ...(await Promise.all(buys)),
  ];
  for (const data of rows) {
    const saved = await page.request.post('/api/ledger/transactions', { data });
    if (!saved.ok()) throw new Error(await saved.text());
  }
  return account_id;
}

/** An AAPL grant and purchase from the employer, and a goal that the first account and they serve
 *  (RM10). */
export async function seedEmployer(page: Page): Promise<void> {
  const awards = [
    { kind: 'rsu', symbol: 'AAPL', day: '2024-05-15', units: 160, sold: 20 },
    { kind: 'espp', symbol: 'AAPL', day: '2026-05-29', units: 20, price: 18 },
  ];
  const accounts = (await (await page.request.get('/api/ledger/accounts')).json()) as {
    id: number;
  }[];
  const goal = {
    name: 'Home',
    day: '2036-12-01',
    amount: 900_000,
    deposit: 2000,
    accounts: accounts.slice(0, 1).map((a) => a.id),
    employer: true,
  };
  for (const [path, data] of [
    ['awards', awards],
    ['goals', goal],
  ] as const) {
    const saved = await page.request.post(`/api/ledger/${path}`, { data });
    if (!saved.ok()) throw new Error(await saved.text());
  }
}

/** Two holdings bought months apart, two years of dividends and an interest (DH5). */
export async function seedIncome(page: Page, account_id: number): Promise<void> {
  const usd = { account_id, currency: 'USD' };
  for (const row of [
    { ...usd, kind: 'deposit', amount: 20_000, day: '2025-03-03' },
    { ...usd, kind: 'buy', symbol: 'SPY', units: 60, price: 120, day: '2025-03-04' },
    { ...usd, kind: 'buy', symbol: 'MSFT', units: 30, price: 200, day: '2025-09-02' },
    ...['2025', '2026'].flatMap((year) =>
      ['03-14', '06-13', '09-12'].map((day) => ({
        ...usd,
        kind: 'dividend',
        symbol: 'SPY',
        amount: 80,
        tax: 20,
        day: `${year}-${day}`,
      })),
    ),
    { account_id, currency: 'ILS', kind: 'interest', amount: 90, tax: 13.5, day: '2026-06-30' },
  ]) {
    const made = await page.request.post('/api/ledger/transactions', { data: row });
    if (!made.ok()) throw new Error(await made.text());
  }
}
