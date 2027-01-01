import type {
  ColumnMapping,
  LedgerAbroadLine,
  LedgerAccount,
  LedgerAward,
  LedgerAwardIn,
  LedgerCause,
  LedgerCurrency,
  LedgerGoal,
  LedgerGoalIn,
  LedgerHolding,
  LedgerKind,
  LedgerPerformance,
  LedgerPreview,
  LedgerStandIn,
  LedgerStressHolding,
  LedgerTaxPapers,
  LedgerTransaction,
  LedgerTransactionIn,
  MappedField,
} from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import type { CsvTable } from '../components/csv.ts';
import { format, plural } from '../components/formatNumber.ts';
import type { PageTab } from '../routes.ts';

/** The tabs of the account chosen; the others are always of the whole portfolio. */
export const BY_ACCOUNT: readonly PageTab<'portfolio'>[] = ['holdings', 'performance', 'decisions'];
/** The tabs of more than two screens: their sections are in a row that stays (UI2). */
export const LONG_TABS: readonly PageTab<'portfolio'>[] = [
  'holdings',
  'decisions',
  'income',
  'stress',
  'risk',
];

/** What the performance is drawn against before another is typed. */
export const DEFAULT_BENCHMARK = '^SP500TR';

/** The growth and the benchmark's from the day `from` on, 100 on it (Performance, and Today's
 *  chart). A benchmark listed after it is flat at 100 until its first close. */
export function growthLines(
  { days, growth, benchmark, benchmark_growth }: LedgerPerformance,
  from = 0,
): { equity: number[]; held: number[]; heldLabel: string } {
  // From the first day both are as computed (1 there), so the page and the card agree.
  const base = from === 0 ? 1 : (growth[from] ?? 1) || 1;
  const equity = growth.slice(from).map((g) => (g / base) * 100);
  const bench = benchmark_growth.slice(from);
  const first = bench.findIndex((b) => b !== null);
  if (first === -1) return { equity, held: equity, heldLabel: 'No benchmark' };
  const start = from === 0 ? 1 : (bench[first] ?? 1);
  return {
    equity,
    held: bench.map((b) => (b === null ? 100 : (b / start) * 100)),
    heldLabel: `${benchmark ?? 'Benchmark'}${first > 0 ? ` (from ${formatDay(days[from + first] ?? '')})` : ''}`,
  };
}

/** What Decisions compares with before another is typed. */
export const DEFAULT_INDEX = 'SPY';

/** The holdings a sale can be tried on (RM1): a Model portfolio has nothing real to sell. */
export const sellable = (rows: readonly LedgerHolding[] | undefined) =>
  (rows ?? []).filter((h) => !h.model);
export const holdingId = (h: { account_id: number; symbol: string }) =>
  `${String(h.account_id)}-${h.symbol}`;

/** How near a sale a loss is bought back (Settings › Tax, RM2). */
export const nearSale = (days: number) =>
  days === 0 ? 'on the day of the sale' : `within ${plural(days, 'day')} of the sale`;

/** How a stand-in's moves are used (RM5). */
export const STAND_IN_HOWS: Record<LedgerStandIn['how'], string> = {
  asis: 'As it is, with its currency',
  hedged: 'With its currency hedged',
  beta: 'At the holding’s beta to it',
};

/** Whose prices stood for a holding, how, and until when. */
export const partText = ({ symbol, how, beta, last }: LedgerStressHolding['parts'][number]) =>
  `${symbol}${beta === null ? '' : ` at a beta of ${format(beta, 'stat')}`}${
    how === 'hedged' ? ', hedged' : ''
  }, to ${formatDay(last)}`;

/** What made money, as Decisions and a day's page name it. */
export function causeName(
  c: { kind: LedgerCause['kind']; name: string; account_id: number | null },
  accounts: readonly LedgerAccount[],
): string {
  if (c.kind === 'holding') return c.name;
  if (c.kind === 'cash') return 'Cash, conversions and interest';
  if (c.kind === 'costs') return 'Account fees and taxes';
  if (c.kind === 'dollar') return 'The dollar’s move';
  return accounts.find((a) => a.id === c.account_id)?.name ?? 'Fund';
}

/** A half-year's months (RM3). */
export const halfText = (half: 1 | 2) => (half === 1 ? 'January–June' : 'July–December');

/** The ledger's words on screen (XY12). */
export const KIND_LABELS: Record<LedgerKind, string> = {
  opening_lot: 'Opening lot',
  buy: 'Buy',
  sell: 'Sell',
  dividend: 'Dividend',
  interest: 'Interest',
  deposit: 'Deposit',
  withdrawal: 'Withdrawal',
  fee: 'Fee',
  tax: 'Tax paid',
  split: 'Split',
  fx: 'Conversion',
  balance: 'Balance',
};
export const KINDS = Object.keys(KIND_LABELS) as LedgerKind[];
/** The kinds a file may hold: a split and a conversion are entered in the form. */
export const IMPORTED_KINDS = KINDS.filter((k) => k !== 'split' && k !== 'fx');

export const ACCOUNT_KINDS: Record<LedgerAccount['kind'], string> = {
  brokerage: 'Brokerage',
  study_fund: 'Study fund',
  provident_fund: 'Provident fund',
  investment_provident_fund: 'Investment provident fund',
  pension: 'Pension',
  cash: 'Cash',
  model: 'Model portfolio',
};
/** The accounts a basket may describe (XY13): the funds of balances and a Model portfolio. */
export const BASKET_KINDS = new Set<LedgerAccount['kind']>([
  'study_fund',
  'provident_fund',
  'investment_provident_fund',
  'pension',
  'model',
]);

export const CURRENCIES: LedgerCurrency[] = ['ILS', 'USD'];

export const FIELD_LABELS: Record<MappedField, string> = {
  day: 'Date',
  kind: 'Kind',
  symbol: 'Symbol',
  units: 'Units',
  price: 'Price',
  amount: 'Total amount',
  fee: 'Commission',
  tax: 'Tax withheld',
  currency: 'Currency',
  value_date: 'Value date',
  note: 'Note',
};
export const FIELDS = Object.keys(FIELD_LABELS) as MappedField[];

export const sign = (currency: LedgerCurrency) => (currency === 'ILS' ? '₪' : '$');
export const money = (value: number | null | undefined, currency: LedgerCurrency) =>
  format(value, 'money', { currency: sign(currency) });
/** A gain or a loss in money, with its sign: +₪55.88. */
export const gainMoney = (value: number | null | undefined, currency: LedgerCurrency) =>
  format(value, 'money', { currency: sign(currency), signed: true });
/** A price of the market's, in money: Hide amounts leaves it (QW5). */
export const unitPrice = (value: number | null | undefined, currency: LedgerCurrency) =>
  format(value, 'money', { currency: sign(currency), yours: false });

/** The day's change (QW4) as a percent of what was there before; null: nothing was. */
export const dayPercent = ({ amount, base }: { amount: number; base: number }) =>
  base > 0 ? (100 * amount) / base : null;

export const unitsText = (n: number) =>
  format(n, Number.isInteger(n) ? 'count' : 'quantity', { yours: true });

/** A transaction in a sentence: "buy of 5 Jan 2026". */
export const transactionName = ({ kind, day }: Pick<LedgerTransaction, 'kind' | 'day'>) =>
  `${KIND_LABELS[kind].toLowerCase()} of ${formatDay(day)}`;

/** The fields the form shows for a kind (the date, currency and note always). */
export function kindFields(kind: LedgerKind) {
  const trade = kind === 'buy' || kind === 'sell' || kind === 'opening_lot';
  const amounts: Partial<Record<LedgerKind, string>> = {
    buy: 'Total amount (instead of the price)',
    sell: 'Total amount (instead of the price)',
    opening_lot: 'Total cost (instead of the price)',
    dividend: 'Gross dividend',
    interest: 'Gross interest',
    deposit: 'Amount',
    withdrawal: 'Amount',
    fee: 'Amount',
    tax: 'Amount (below 0: a refund)',
    fx: 'Amount converted',
    balance: 'Balance',
  };
  return {
    symbol: trade || kind === 'dividend' || kind === 'split',
    units: trade,
    price: trade,
    amount: amounts[kind] ?? null,
    fee: trade || kind === 'fx',
    tax: kind === 'dividend' || kind === 'interest',
    ratio: kind === 'split',
    conversion: kind === 'fx',
  };
}

/** Headers named as Israeli banks and brokers often name them, in English or Hebrew. */
const GUESSES: [MappedField, RegExp][] = [
  ['value_date', /value date|תאריך ערך/i],
  ['day', /^(trade )?date$|^תאריך( ביצוע| עסקה| מסחר| פעולה)?$/i],
  ['kind', /^(type|action|kind|activity)$|סוג|פעולה/i],
  ['symbol', /symbol|ticker|security|נייר|סימול/i],
  ['units', /quantity|^qty$|units|כמות/i],
  ['price', /^price$|שער(?! (המרה|חליפין))|מחיר/i],
  ['amount', /amount|total|סכום|תמורה/i],
  ['fee', /commission|fee|עמלה/i],
  ['tax', /tax|(?<!\p{L})ה?מס(?!\p{L})/iu],
  ['currency', /currency|מטבע/i],
  ['note', /note|description|הערה|תיאור/i],
];

/** A first mapping from the file's headers (each field its first matching header, once). */
export function guessMapping(headers: string[]): ColumnMapping['columns'] {
  const columns: ColumnMapping['columns'] = {};
  const used = new Set<string>();
  for (const [field, pattern] of GUESSES) {
    const header = headers.find((h) => !used.has(h) && pattern.test(h.trim()));
    if (header !== undefined) {
      columns[field] = header;
      used.add(header);
    }
  }
  return columns;
}

/** The kind column's values that are not a kind's own name: each needs a kind. */
export function kindValues(preview: LedgerPreview, mapping: ColumnMapping): string[] {
  const header = mapping.columns.kind;
  const at = header === undefined ? -1 : preview.headers.indexOf(header);
  if (at === -1) return [];
  const own = new Set<string>(KINDS);
  const values = new Set<string>();
  for (const row of preview.rows) {
    const value = (row.cells[at] ?? '').trim();
    if (value !== '' && !own.has(value.toLowerCase())) values.add(value);
  }
  return [...values].sort();
}

/** "3 of 5 rows" for the import's button and summary. */
export const rowsText = (valid: number, all: number) =>
  `${format(valid, 'count')} of ${format(all, 'count')} rows`;

/** The transaction form's text fields, as typed. */
export type FormText = Record<
  'symbol' | 'units' | 'price' | 'amount' | 'fee' | 'tax' | 'ratio' | 'to_amount',
  string
>;

/** The form's fields from a saved transaction (UI2), or from what a new one starts with. A trade
 *  has its price when units times it is exactly the total kept, else the total: saved unchanged,
 *  it is the same transaction. */
export function formText(of: Partial<LedgerTransaction>): FormText {
  const said = (value: string | number | null | undefined) => String(value ?? '');
  const text: FormText = {
    symbol: said(of.symbol),
    units: said(of.units),
    price: '',
    amount: said(of.amount),
    fee: of.fee === 0 ? '' : said(of.fee),
    tax: of.tax === 0 ? '' : said(of.tax),
    ratio: said(of.ratio),
    to_amount: said(of.to_amount),
  };
  const { units, amount } = of;
  if (of.kind !== undefined && kindFields(of.kind).price && units != null && amount != null) {
    const price = Math.round((1e6 * amount) / units) / 1e6;
    if (price > 0 && price * units === amount) return { ...text, price: String(price), amount: '' };
  }
  return text;
}

const typed = (text: string): number | null => (text.trim() === '' ? null : Number(text));

/** The form's values as the API's transaction (the fields its kind does not use left out). */
export function transactionBody(
  account: number,
  kind: LedgerKind,
  day: string,
  currency: LedgerCurrency,
  text: FormText,
  note: string,
): LedgerTransactionIn {
  const show = kindFields(kind);
  return {
    account_id: account,
    kind,
    day,
    currency,
    symbol: show.symbol ? text.symbol.trim() || null : null,
    units: show.units ? typed(text.units) : null,
    price: show.price ? typed(text.price) : null,
    amount: show.amount !== null ? typed(text.amount) : null,
    fee: show.fee ? (typed(text.fee) ?? 0) : 0,
    tax: show.tax ? (typed(text.tax) ?? 0) : 0,
    ratio: show.ratio ? typed(text.ratio) : null,
    to_currency: show.conversion ? (currency === 'ILS' ? 'USD' : 'ILS') : null,
    to_amount: show.conversion ? typed(text.to_amount) : null,
    note: note.trim(),
  };
}

/** The rows by Form 1325's columns, at full precision. */
export function papersTable(data: LedgerTaxPapers, names: ReadonlyMap<number, string>): CsvTable {
  return {
    headers: [
      'Half-year',
      'Issuer',
      'Account',
      'Symbol',
      'Name',
      'Units',
      'Bought',
      'Cost (A)',
      "1 + the index's rise (B)",
      'Adjusted cost (C)',
      'Sold',
      'Proceeds (D)',
      'Gain',
      'Loss',
    ],
    rows: data.tables.flatMap((t) =>
      t.rows.map((r) => [
        t.half,
        t.abroad ? 'Abroad' : 'Israel',
        names.get(r.account_id) ?? '',
        r.symbol,
        r.name,
        r.units,
        r.buy_day,
        r.cost,
        r.rise,
        r.adjusted,
        r.day,
        r.proceeds,
        r.gain,
        r.loss,
      ]),
    ),
  };
}

/** What a line of Form 1324 (RM11) is of. */
export const ABROAD_KINDS: Record<LedgerAbroadLine['kind'], string> = {
  dividends: 'Dividends',
  interest: 'Interest',
  sales: 'Listed securities, total of the sales',
};
export const COUNTRIES = { IL: 'Israel', US: 'United States', other: 'Another country' } as const;

/** The lines of Form 1324, at full precision. */
export const abroadTable = ({ abroad }: LedgerTaxPapers): CsvTable => ({
  headers: [
    'Income field',
    'Tax field',
    'Kind',
    'Country',
    'Symbols',
    'Gross',
    'Loss set against it',
    'Income',
    'Tax paid abroad',
  ],
  rows: abroad.lines.map((x) => [
    x.income_field,
    x.tax_field,
    ABROAD_KINDS[x.kind],
    x.country === null ? '' : COUNTRIES[x.country],
    x.symbols.join(' '),
    x.gross,
    x.set_off,
    x.income,
    x.withheld,
  ]),
});

/** An employer's award (RM10) by what tells it from the others. */
export const awardName = ({ symbol, kind, day }: LedgerAwardIn) =>
  `${symbol} ${kind.toUpperCase()} of ${formatDay(day)}`;

/** The section the ledger's health points to (RM10). */
export const SHARES_ID = 'employer-shares';

/** What is saved of an award; `saved` keeps a split since then in sight after an undo. */
export const awardIn = ({
  kind,
  symbol,
  day,
  units,
  price,
  vest_years,
  cliff_months,
  vest_every,
  sold,
  saved,
}: LedgerAward): LedgerAwardIn => ({
  kind,
  symbol,
  day,
  units,
  price,
  vest_years,
  cliff_months,
  vest_every,
  sold,
  saved,
});

/** What is saved of a goal (RM10). */
export const goalIn = ({
  name,
  day,
  amount,
  linked,
  deposit,
  accounts,
  employer,
}: LedgerGoal): LedgerGoalIn => ({ name, day, amount, linked, deposit, accounts, employer });
