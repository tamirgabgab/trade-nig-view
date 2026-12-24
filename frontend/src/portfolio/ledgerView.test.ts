import { transactionIn, type LedgerPreview, type LedgerTransaction } from '../api/ledger.ts';
import {
  formText,
  guessMapping,
  kindFields,
  kindValues,
  netWorth,
  rowsText,
  transactionBody,
} from './ledgerView.ts';

const TEXT = {
  symbol: ' aapl ',
  units: '10',
  price: '100.5',
  amount: '',
  fee: '1',
  tax: '3',
  ratio: '4',
  to_amount: '360',
};

describe('The ledger view (XY12)', () => {
  it('guesses a mapping from Hebrew and English headers, each header once', () => {
    expect(
      guessMapping([
        'תאריך',
        'תאריך ערך',
        'סוג פעולה',
        'נייר',
        'כמות',
        'שער',
        'סכום',
        'עמלה',
        'מטבע',
      ]),
    ).toEqual({
      day: 'תאריך',
      value_date: 'תאריך ערך',
      kind: 'סוג פעולה',
      symbol: 'נייר',
      units: 'כמות',
      price: 'שער',
      amount: 'סכום',
      fee: 'עמלה',
      currency: 'מטבע',
    });
    expect(
      guessMapping(['Trade Date', 'Action', 'Symbol', 'Quantity', 'Price', 'Commission']),
    ).toEqual({
      day: 'Trade Date',
      kind: 'Action',
      symbol: 'Symbol',
      units: 'Quantity',
      price: 'Price',
      fee: 'Commission',
    });
    expect(guessMapping(['a', 'b'])).toEqual({});
  });

  it("lists the kind column's values that need a kind", () => {
    const preview = {
      headers: ['date', 'type'],
      rows: [
        { line: 2, cells: ['1', 'קנייה'], transaction: null, error: null },
        { line: 3, cells: ['1', 'buy'], transaction: null, error: null },
        { line: 4, cells: ['1', ' קנייה '], transaction: null, error: null },
        { line: 5, cells: ['1', 'מכירה'], transaction: null, error: null },
      ],
    } as unknown as LedgerPreview;
    const mapping = {
      columns: { kind: 'type' },
      day_first: true,
      currency: 'ILS',
      agorot: false,
    } as const;
    expect(kindValues(preview, mapping)).toEqual(['מכירה', 'קנייה']);
    expect(kindValues(preview, { ...mapping, columns: {} })).toEqual([]);
  });

  it('shows the fields each kind uses', () => {
    expect(kindFields('buy')).toMatchObject({
      symbol: true,
      units: true,
      price: true,
      fee: true,
      tax: false,
    });
    expect(kindFields('dividend')).toMatchObject({
      symbol: true,
      units: false,
      tax: true,
      amount: 'Gross dividend',
    });
    expect(kindFields('interest')).toMatchObject({
      symbol: false,
      tax: true,
      amount: 'Gross interest',
    });
    expect(kindFields('split')).toMatchObject({ symbol: true, ratio: true, amount: null });
    expect(kindFields('fx')).toMatchObject({ conversion: true, fee: true, symbol: false });
    expect(kindFields('balance')).toMatchObject({ symbol: false, amount: 'Balance' });
  });

  it("sends only the fields a transaction's kind uses", () => {
    expect(transactionBody(1, 'buy', '2026-01-05', 'USD', TEXT, ' first ')).toEqual({
      account_id: 1,
      kind: 'buy',
      day: '2026-01-05',
      currency: 'USD',
      symbol: 'aapl',
      units: 10,
      price: 100.5,
      amount: null,
      fee: 1,
      tax: 0,
      ratio: null,
      to_currency: null,
      to_amount: null,
      note: 'first',
    });
    expect(
      transactionBody(1, 'fx', '2026-01-05', 'USD', { ...TEXT, amount: '100' }, ''),
    ).toMatchObject({
      symbol: null,
      amount: 100,
      to_currency: 'ILS',
      to_amount: 360,
      fee: 1,
      units: null,
    });
    expect(transactionBody(1, 'split', '2026-01-05', 'USD', TEXT, '')).toMatchObject({
      symbol: 'aapl',
      ratio: 4,
      amount: null,
      fee: 0,
    });
  });

  it('counts rows through format', () => {
    expect(rowsText(1234, 2000)).toBe('1,234 of 2,000 rows');
  });
});

test('net worth adds the apartment less its mortgage from its purchase, held after its end (XY16)', () => {
  const path = [
    { date: '2025-01-15', value: 1_000_000, balance: 600_000 },
    { date: '2025-02-15', value: 1_010_000, balance: 598_000 },
  ];
  const days = ['2025-01-14', '2025-01-15', '2025-02-14', '2025-02-15', '2025-03-01'];
  expect(netWorth(days, [10, 20, 30, 40, 50], path)).toEqual([
    10, 400_020, 400_030, 412_040, 412_050,
  ]);
  expect(netWorth(days, [1, 2, 3, 4, 5], [])).toEqual([1, 2, 3, 4, 5]);
});

it('guesses no tax from a number or a trade day, and no price from a rate (RM11)', () => {
  expect(
    guessMapping(['מספר אסמכתא', 'תאריך פעולה', 'שער המרה', 'שער', 'מס במקור', 'ניכוי המס']),
  ).toEqual({ day: 'תאריך פעולה', price: 'שער', tax: 'מס במקור' });
});

describe('a saved transaction in the form (UI2)', () => {
  const T = {
    id: 5,
    account_id: 1,
    day: '2026-01-05',
    kind: 'buy',
    currency: 'USD',
    symbol: 'AAPL',
    units: 7,
    price: 189.55,
    amount: 7 * 189.55,
    fee: 1.5,
    tax: 0,
    ratio: null,
    to_currency: null,
    to_amount: null,
    value_date: null,
    note: '',
    import_id: null,
    as_imported: null,
    warning: null,
  } as const;

  it('shows its price when units times it is the total kept, else the total', () => {
    expect(formText(T)).toMatchObject({ units: '7', price: '189.55', amount: '', fee: '1.5' });
    const thirds = { ...T, units: 3, amount: 100, price: 100 / 3 };
    expect(formText(thirds)).toMatchObject({ price: '', amount: '100' });
    expect(formText({ ...T, kind: 'opening_lot', amount: 0 })).toMatchObject({ amount: '0' });
  });

  it('saved unchanged, it is the same transaction', () => {
    const others: LedgerTransaction[] = [
      T,
      { ...T, units: 0.1, amount: 0.1 * 0.3 },
      { ...T, units: 3, amount: 100 },
      { ...T, kind: 'dividend', units: null, amount: 12, fee: 0, tax: 3 },
      { ...T, kind: 'split', units: null, amount: null, fee: 0, ratio: 4 },
      { ...T, kind: 'tax', symbol: null, units: null, amount: -20, fee: 0 },
      {
        ...T,
        kind: 'fx',
        symbol: null,
        units: null,
        amount: 100,
        to_currency: 'ILS',
        to_amount: 365,
      },
    ];
    for (const t of others) {
      const body = transactionBody(t.account_id, t.kind, t.day, t.currency, formText(t), t.note);
      const total = body.amount ?? (body.price == null ? null : body.price * (body.units ?? 0));
      expect({ ...body, amount: total, price: null, value_date: null }).toEqual({
        ...transactionIn(t),
        price: null,
      });
    }
  });
});
