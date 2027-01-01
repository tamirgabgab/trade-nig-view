import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { useIssuerStore } from '../store/issuerStore.ts';
import { savedNow } from '../store/settingsSync.ts';
import { post } from '../store/windowLink.ts';
import {
  apiDelete,
  apiGet,
  apiPost,
  apiPut,
  checked,
  ServerDownError,
  type Schemas,
} from './client.ts';
import type { EquityPlanRequest } from './planner.ts';
import { settled } from './settled.ts';

/**
 * The real portfolio's ledger (XY12, ADR 0190): `/api/ledger`. Typed or imported from a file;
 * nothing here reaches a broker. Claude reads it only with XY16's switch on.
 */
export type LedgerAccount = Schemas['LedgerAccount'];
export type LedgerAccountIn = Schemas['LedgerAccountIn'];
export type LedgerTransaction = Schemas['LedgerTransaction'];
export type LedgerTransactionIn = Schemas['LedgerTransactionIn'];
export type LedgerChangeIn = Schemas['LedgerChangeIn'];
export type LedgerHoldings = Schemas['LedgerHoldings'];
export type LedgerHolding = Schemas['LedgerHolding'];
export type LedgerCause = Schemas['LedgerCause'];
export type LedgerOverview = Schemas['LedgerOverview'];
export type LedgerImportIn = Schemas['LedgerImportIn'];
export type LedgerPreview = Schemas['LedgerPreview'];
export type LedgerImported = Schemas['LedgerImported'];
export type LedgerImport = Schemas['LedgerImport'];
export type ColumnMapping = Schemas['ColumnMapping'];
export type LedgerSplits = Schemas['LedgerSplits'];
export type LedgerKind = LedgerTransaction['kind'];
export type LedgerCurrency = LedgerTransaction['currency'];
/** What a value of a file's kind column maps to: a kind, or `tax_refund` (a tax below 0). */
export type KindValue = NonNullable<ColumnMapping['kinds']>[string];
/** A column the mapping names (the API's `Field_`). */
export type MappedField =
  | 'day'
  | 'kind'
  | 'symbol'
  | 'units'
  | 'price'
  | 'amount'
  | 'fee'
  | 'tax'
  | 'currency'
  | 'value_date'
  | 'note';

export const LEDGER_KEY = ['ledger'];

function list<T>(what: string) {
  return (body: unknown): T[] => {
    if (!Array.isArray(body)) throw new Error(`The ${what} answer is not a list`);
    return body as T[];
  };
}

const get =
  <T>(path: string, parse: (b: unknown) => T) =>
  () =>
    apiGet(`/ledger${path}`, parse);

export const useLedgerAccounts = () =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'accounts'],
    queryFn: get('/accounts', list<LedgerAccount>('accounts')),
  });

export const useLedgerTransactions = () =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'transactions'],
    queryFn: get('/transactions', list<LedgerTransaction>('transactions')),
  });

export const useLedgerHoldings = () =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'holdings'],
    queryFn: get('/holdings', (b) => checked(b, 'holdings', 'holdings') as LedgerHoldings),
  });

/** The page's headline and each holding's numbers of today (QW4). */
/** `every` (ms): read again so often, for a page left open (Today's). */
export const useLedgerOverview = (every: number | false = false) =>
  useQuery({
    refetchInterval: every,
    queryKey: [...LEDGER_KEY, 'overview'],
    queryFn: get('/overview', (b) => checked(b, 'holdings', 'overview') as LedgerOverview),
    // Its refusal (dollars and no rate) is the answer, and Holdings waits for it.
    retry: (_, e) => e instanceof ServerDownError,
  });

export const useLedgerImports = () =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'imports'],
    queryFn: get('/imports', list<LedgerImport>('imports')),
  });

export const useLedgerMappings = () =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'mappings'],
    queryFn: get('/mappings', (b) => b as Record<string, ColumnMapping>),
  });

/** Reads Yahoo once a held symbol: only on the user's click. */
export const useLedgerSplits = (enabled: boolean) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'splits'],
    queryFn: get('/splits', (b) => checked(b, 'proposals', 'splits') as LedgerSplits),
    enabled,
  });

/** The reads that price and tax every holding, or walk years of days. */
const HEAVY = [
  'overview',
  'allocation days',
  'if-sold',
  'employer',
  'goals',
  'goal path',
  'year-end',
  'health',
  'var',
  'sales',
  'rules',
];

/** Every ledger mutation refreshes every ledger read, and waits for them: they are small, but for
 *  the heavy ones, which refresh on their own. */
function useLedgerMutation<A, R>(fn: (arg: A) => Promise<R>, scope?: { id: string }) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: fn,
    ...(scope && { scope }),
    onSettled: settled(() => {
      post({ kind: 'ledger' });
      void client.invalidateQueries({ queryKey: ['today'] }); // its rows of the portfolio (DH9)
      for (const heavy of HEAVY) {
        void client.invalidateQueries({ queryKey: [...LEDGER_KEY, heavy] });
      }
      return client.invalidateQueries({
        queryKey: LEDGER_KEY,
        predicate: ({ queryKey }) => !HEAVY.includes(queryKey[LEDGER_KEY.length] as string),
      });
    }),
  });
}

export const useAddAccount = () =>
  useLedgerMutation((body: LedgerAccountIn) =>
    apiPost('/ledger/accounts', body, (b) => checked(b, 'id', 'account') as LedgerAccount),
  );

export const useDeleteAccount = () =>
  useLedgerMutation((id: number) => apiDelete(`/ledger/accounts/${String(id)}`));

export const useAddTransaction = () =>
  useLedgerMutation((body: LedgerTransactionIn | Schemas['LedgerAddIn']) =>
    apiPost(
      '/ledger/transactions',
      body,
      (b) => checked(b, 'id', 'transaction') as LedgerTransaction,
    ),
  );

/** A transaction changed in its place (UI2): it stays in its import. */
export const useChangeTransaction = () =>
  useLedgerMutation(
    ({
      id,
      ...body
    }: { id: number } & Pick<LedgerChangeIn, 'transaction'> & Partial<LedgerChangeIn>) =>
      apiPut(
        `/ledger/transactions/${String(id)}`,
        body,
        (b) => checked(b, 'said', 'change') as Schemas['LedgerChanged'],
      ),
  );

export const useDeleteTransaction = () =>
  useLedgerMutation((id: number) => apiDelete(`/ledger/transactions/${String(id)}`));

export const previewImport = (body: LedgerImportIn) =>
  apiPost('/ledger/import/preview', body, (b) => checked(b, 'headers', 'preview') as LedgerPreview);

export const useCommitImport = () =>
  useLedgerMutation((body: LedgerImportIn) =>
    apiPost('/ledger/import', body, (b) => checked(b, 'import_id', 'import') as LedgerImported),
  );

export const useUndoImport = () =>
  useLedgerMutation((id: number) => apiDelete(`/ledger/imports/${String(id)}`));

export const useSaveMapping = () =>
  useLedgerMutation(({ name, mapping }: { name: string; mapping: ColumnMapping }) =>
    apiPut(`/ledger/mappings/${encodeURIComponent(name)}`, mapping, () => undefined),
  );

/** What is saved of a transaction, to put it back as it was (Undo). */
export function transactionIn(t: LedgerTransaction): LedgerTransactionIn {
  return {
    account_id: t.account_id,
    day: t.day,
    kind: t.kind,
    currency: t.currency,
    symbol: t.symbol,
    units: t.units,
    amount: t.amount,
    fee: t.fee,
    tax: t.tax,
    ratio: t.ratio,
    to_currency: t.to_currency,
    to_amount: t.to_amount,
    value_date: t.value_date,
    note: t.note,
  };
}

/** A file's bytes as base64 (the import sends them in JSON). */
export async function fileBase64(file: Blob): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let text = '';
  for (let i = 0; i < bytes.length; i += 0x8000) {
    text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  }
  return btoa(text);
}

/* XY13 (ADR 0191): the value and returns, a fund's basket and the user's own prices. */
export type LedgerPerformance = Schemas['LedgerPerformance'];
export type LedgerBasket = Schemas['LedgerBasket'];
export type LedgerPrice = Schemas['LedgerPrice'];

/** The daily value of an account, or of every real one (null); the Planner's Track tab reads it. */
export const performanceQuery = (
  account: number | null,
  currency: LedgerCurrency,
  benchmark: string,
) => ({
  queryKey: [...LEDGER_KEY, 'performance', account, currency, benchmark],
  queryFn: () => {
    const query = new URLSearchParams({ currency, benchmark });
    if (account !== null) query.set('account_id', String(account));
    return apiGet(
      `/ledger/performance?${query.toString()}`,
      (b) => checked(b, 'days', 'performance') as LedgerPerformance,
    );
  },
});

export const useLedgerPerformance = (
  account: number | null,
  currency: LedgerCurrency,
  benchmark: string,
) => useQuery(performanceQuery(account, currency, benchmark));

/** One month of an account, or of every real one (DH8): the printed report's. */
export type LedgerMonthReport = Schemas['LedgerMonthReport'];
export const useLedgerMonth = (
  month: string,
  account: number | null,
  currency: LedgerCurrency,
  benchmark: string,
) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'month', month, account, currency, benchmark],
    queryFn: ({ signal }) => {
      const query = new URLSearchParams({ month, currency, benchmark });
      if (account !== null) query.set('account_id', String(account));
      return apiGet(
        `/ledger/month?${query.toString()}`,
        (b) => checked(b, 'lines', 'month') as LedgerMonthReport,
        { signal },
      );
    },
  });

export const useLedgerBaskets = () =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'baskets'],
    queryFn: get('/baskets', (b) => b as Record<string, LedgerBasket>),
  });

export const useSaveBasket = () =>
  useLedgerMutation(({ account, basket }: { account: number; basket: LedgerBasket }) =>
    apiPut(`/ledger/baskets/${String(account)}`, basket, () => undefined),
  );

export const useDeleteBasket = () =>
  useLedgerMutation((account: number) => apiDelete(`/ledger/baskets/${String(account)}`));

export const useLedgerPrices = () =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'prices'],
    queryFn: get('/prices', (b) => b as Record<string, LedgerPrice[]>),
  });

export const useSetPrice = () =>
  useLedgerMutation(({ symbol, price }: { symbol: string; price: LedgerPrice }) =>
    apiPut(`/ledger/prices/${encodeURIComponent(symbol)}`, price, () => undefined),
  );

/** A file of one symbol's prices (DH3): read beside what the ledger has, then saved as days, whose
 *  undo is the days as they were. */
export type PriceFilePreview = Schemas['PriceFilePreview'];
export type PriceFileIn = Schemas['PriceFileIn'];
export type LedgerPriceDay = Schemas['LedgerPriceDay'];
export const previewPrices = (symbol: string, body: PriceFileIn) =>
  apiPost(
    `/ledger/price-file/${encodeURIComponent(symbol)}`,
    body,
    (b) => checked(b, 'rows', 'price file') as PriceFilePreview,
  );
export const useSetPriceDays = () =>
  useLedgerMutation(({ symbol, days }: { symbol: string; days: LedgerPriceDay[] }) =>
    apiPut(`/ledger/price-days/${encodeURIComponent(symbol)}`, { days }, () => undefined),
  );

export const useDeletePrice = () =>
  useLedgerMutation(({ symbol, day }: { symbol: string; day: string }) =>
    apiDelete(`/ledger/prices/${encodeURIComponent(symbol)}?day=${day}`),
  );

/* XY14 and XY15 (ADR 0194): allocation, targets, the rebalancing plan, each account's fee and
 * exemption, the risk, the income and the tax by year. The plan is computed, never sent. */
export type LedgerAllocation = Schemas['LedgerAllocation'];
export type LedgerGroup = Schemas['LedgerGroup'];
export type LedgerDimension = Schemas['LedgerPlanIn']['dimension'];
export type LedgerPlan = Schemas['LedgerPlan'];
export type LedgerPlanIn = Schemas['LedgerPlanIn'];
export type LedgerPlanTrade = Schemas['LedgerPlanTrade'];
export type LedgerTerms = Schemas['LedgerTerms'];
export type LedgerTermsIn = Schemas['LedgerTermsIn'];
export type LedgerRisk = Schemas['LedgerRisk'];
export type LedgerCheck = Schemas['LedgerCheck'];
export type LedgerIncome = Schemas['LedgerIncome'];
export type LedgerCarriedLoss = Schemas['LedgerCarriedLossIn'];

export const useLedgerAllocation = () =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'allocation'],
    queryFn: get('/allocation', (b) => checked(b, 'dimensions', 'allocation') as LedgerAllocation),
  });

/** Each group's value by day in one dimension (DH5). */
export const useLedgerAllocationDays = (dimension: LedgerDimension) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'allocation days', dimension],
    queryFn: get(
      `/allocation/days?dimension=${dimension}`,
      (b) => checked(b, 'groups', 'allocation over time') as Schemas['LedgerAllocationDays'],
    ),
  });

/** A read of what the backend computes with the saved settings: `settings` (the ones it reads)
 *  are in the key, and the change waiting to be saved is sent first. */
const withSettings =
  <T>(path: string, parse: (b: unknown) => T) =>
  async () => {
    await savedNow();
    return apiGet(`/ledger${path}`, parse);
  };

export const useLedgerRisk = (settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'risk', settings],
    queryFn: withSettings('/risk', (b) => checked(b, 'checks', 'risk') as LedgerRisk),
  });

/* RM6 (ADR 0236): a week's and a month's VaR, and the three horizons' tested on the past. */
export type LedgerVar = Schemas['LedgerVar'];
export type VarPast = 'long' | 'recent';
export const useLedgerVar = (past: VarPast, settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'var', past, settings],
    queryFn: withSettings(`/var?past=${past}`, (b) => checked(b, 'today', 'var') as LedgerVar),
    placeholderData: keepPreviousData,
  });

/* RM5 (ADR 0232): past episodes and shocks on today's holdings, and hedging the dollar. */
export type LedgerStress = Schemas['LedgerStress'];
export type LedgerStressHolding = Schemas['LedgerStressHolding'];
export type LedgerStandIn = Schemas['LedgerStandInIn'];
/** What RM6 reverses from: a loss in percent or shekels, over a length. */
export type LossUnit = 'percent' | 'ils';
export type LossOver = 'month' | 'quarter' | 'year';
/** The shock in percent (undefined: not shocked), and the period's days. */
interface StressAsked {
  loss?: number | undefined;
  loss_unit: LossUnit;
  over: LossOver;
  spy_pct?: number | undefined;
  usd_pct?: number | undefined;
  together: boolean;
  start?: string | undefined;
  end?: string | undefined;
  /** With the employer's vested shares (RM10). */
  employer?: true;
}

/** The fields asked for, the undefined ones left out. */
const queryOf = (asked: object) => {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(asked)) if (v !== undefined) params.set(k, String(v));
  return params.toString();
};

export const useLedgerStress = (asked: StressAsked) => {
  const query = queryOf(asked);
  return useQuery({
    queryKey: [...LEDGER_KEY, 'stress', query],
    queryFn: get(`/stress?${query}`, (b) => checked(b, 'episodes', 'stress') as LedgerStress),
    placeholderData: keepPreviousData,
  });
};

/** What stands for a holding before it had prices; null: back to the suggestion. */
export const useSaveStandIn = () =>
  useLedgerMutation(({ symbol, body }: { symbol: string; body: LedgerStandIn | null }) => {
    const path = `/ledger/stand-ins/${encodeURIComponent(symbol)}`;
    return body === null ? apiDelete(path) : apiPut(path, body, () => undefined);
  });

/* RM7 (ADR 0234): what made the profit, and the same money in an index and left untouched. */
export type LedgerDecisions = Schemas['LedgerDecisions'];
interface DecisionsAsked {
  account_id?: number | undefined;
  currency: LedgerCurrency;
  index: string;
  dividend_tax: boolean;
  funds: boolean;
  period: 'all' | 'ytd' | 'year';
  /** In place of the period. */
  start?: string | undefined;
}

export const useLedgerDecisions = (asked: DecisionsAsked, settings: unknown) => {
  const query = queryOf(asked);
  const whose = `${asked.currency} ${String(asked.account_id)}`;
  return useQuery({
    queryKey: [...LEDGER_KEY, 'decisions', whose, query, settings],
    queryFn: withSettings(
      `/decisions?${query}`,
      (b) => checked(b, 'years', 'decisions') as LedgerDecisions,
    ),
    // The last answer stays while the next one comes, but never under another currency or account.
    placeholderData: (last: LedgerDecisions | undefined, before) =>
      before?.queryKey.includes(whose) === true ? last : undefined,
  });
};

/* RM8 (ADR 0238): each sale against what its money bought, what the portfolio costs a year, and
   the funds' own fees. */
export type LedgerSales = Schemas['LedgerSales'];
export type LedgerCosts = Schemas['LedgerCosts'];
export type LedgerFund = Schemas['LedgerFund'];

export const useLedgerSales = (
  asked: Pick<DecisionsAsked, 'account_id' | 'currency' | 'index'>,
  settings: unknown,
) => {
  const query = queryOf(asked);
  return useQuery({
    queryKey: [...LEDGER_KEY, 'sales', query, settings],
    queryFn: withSettings(`/sales?${query}`, (b) => checked(b, 'sales', 'sales') as LedgerSales),
  });
};

export const useLedgerCosts = (settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'costs', settings],
    queryFn: withSettings('/costs', (b) => checked(b, 'funds', 'costs') as LedgerCosts),
  });

/** Each fund's yearly fee in percent; null: back to the suggestion. */
export const useSaveFundFees = () =>
  useLedgerMutation((body: Record<string, number | null>) =>
    apiPut('/ledger/fund-fees', body, () => undefined),
  );

/* RM4 (ADR 0228): the ledger's health, and the daily check run now. */
export type LedgerIssue = Schemas['LedgerIssue'];
export type LedgerUsAssets = Schemas['LedgerUsAssets'];
export type LedgerIdleCash = Schemas['LedgerIdleCash'];

export const useLedgerHealth = (settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'health', settings],
    queryFn: withSettings(
      '/health',
      (b) => checked(b, 'issues', 'health') as Schemas['LedgerHealth'],
    ),
  });

/** How many messages the check wrote to the notification centre. */
export function useCheckNow() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await savedNow(); // it reads the saved Settings › Portfolio
      return apiPost(
        '/ledger/guard/check',
        {},
        (b) => (b as Schemas['LedgerGuardChecked']).messages,
      );
    },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['inbox'] });
      void client.invalidateQueries({ queryKey: LEDGER_KEY });
    },
  });
}

export const useLedgerIncome = (settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'income', settings],
    queryFn: withSettings('/income', (b) => checked(b, 'years', 'income') as LedgerIncome),
    // The tab stays as it was, the year picked in it too, while a changed tax rule is counted.
    placeholderData: keepPreviousData,
  });

/* RM1 (ADR 0218): the portfolio if sold today, and a sale tried out. Both read; nothing is sold. */
export type LedgerIfSold = Schemas['LedgerIfSold'];
export type LedgerSale = Schemas['LedgerSale'];
export type LedgerSaleIn = Schemas['LedgerSaleIn'];
export type LedgerSaleTax = Schemas['LedgerSaleTax'];

export const useLedgerIfSold = (settings: unknown, enabled = true) =>
  useQuery({
    enabled,
    queryKey: [...LEDGER_KEY, 'if-sold', settings],
    queryFn: withSettings('/if-sold', (b) => checked(b, 'holdings', 'if-sold') as LedgerIfSold),
    retry: false, // its refusal is the answer
  });

/** The sale of `body` (null: not typed yet); the one before stays while the next is computed. */
export const useLedgerSale = (body: LedgerSaleIn | null, settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'sale', settings, body],
    queryFn: async () => {
      await savedNow();
      return apiPost('/ledger/sale', body, (b) => checked(b, 'lots', 'sale') as LedgerSale);
    },
    enabled: body !== null,
    placeholderData: keepPreviousData,
    retry: false, // a refusal is the answer: no sale of before stands in for it while it is asked again
  });

/* RM2 (ADR 0222): the year-end list. It reads; nothing is sold. */
export type LedgerYearEnd = Schemas['LedgerYearEnd'];
export type LedgerHoldingKey = Schemas['LedgerHoldingKey'];

/** The holdings at a loss, with the lines of `left_out` not in the joint saving. */
export const useLedgerYearEnd = (left_out: LedgerHoldingKey[], settings: unknown, enabled = true) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'year-end', settings, left_out],
    queryFn: async () => {
      await savedNow();
      return apiPost(
        '/ledger/year-end',
        { left_out },
        (b) => checked(b, 'lines', 'year-end') as LedgerYearEnd,
      );
    },
    enabled,
    placeholderData: keepPreviousData,
    retry: false, // its refusal is the answer
  });

/* TX2 (ADR 0310): one tax year on a page (null: this one). Computed and returned. */
export type LedgerYearPage = Schemas['LedgerYearPage'];

export const useLedgerTaxYear = (year: number | null, settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'tax-year', year, settings],
    queryFn: withSettings(
      `/tax-year${year === null ? '' : `?year=${String(year)}`}`,
      (b) => checked(b, 'banks', 'tax year') as LedgerYearPage,
    ),
    placeholderData: keepPreviousData,
    retry: false, // its refusal is the answer
  });

/* TX3 (ADR 0311): a sale today beside the same sale on a later day. Computed and returned. */
export type LedgerWait = Schemas['LedgerWait'];
export type LedgerWaitLine = LedgerWait['lines'][number];

/** Every holding, or one with the units of it. */
export const useLedgerWait = (body: Schemas['LedgerWaitIn'], settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'wait', body, settings],
    queryFn: async () => {
      await savedNow();
      return apiPost('/ledger/wait', body, (b) => checked(b, 'lines', 'wait') as LedgerWait);
    },
    placeholderData: keepPreviousData,
    retry: false, // its refusal is the answer
  });

/* RM3 (ADR 0225): the papers of sales with no Israeli tax withheld. Nothing is filed or sent. */
export type LedgerTaxPapers = Schemas['LedgerTaxPapers'];
export type LedgerAbroadLine = Schemas['LedgerAbroadLine'];
export type LedgerPaperTable = Schemas['LedgerPaperTable'];
export type LedgerHalfYear = Schemas['LedgerHalfYear'];
export type LedgerAdvanceDue = Schemas['LedgerAdvanceDue'];

/** The papers of `year` (null: the one whose report is next). */
export const useLedgerTaxPapers = (year: number | null, settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'tax-papers', year, settings],
    queryFn: withSettings(
      `/tax-papers${year === null ? '' : `?year=${String(year)}`}`,
      (b) => checked(b, 'halves', 'tax papers') as LedgerTaxPapers,
    ),
    placeholderData: keepPreviousData,
  });

/** The report Today reminds of; null: none. */
export const useLedgerAdvanceDue = (settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'advance-due', settings],
    queryFn: withSettings('/advance-due', (b) => b as LedgerAdvanceDue | null),
  });

type HalfYear = Pick<LedgerHalfYear, 'half'> & { year: number };
const advancePath = ({ year, half }: HalfYear) =>
  `/ledger/advances/${String(year)}/${String(half)}`;

export const useSaveAdvance = () =>
  useLedgerMutation(({ paid, ...at }: HalfYear & { paid: number | null }) =>
    apiPut(advancePath(at), { paid }, () => undefined),
  );

export const useDeleteAdvance = () =>
  useLedgerMutation((at: HalfYear) => apiDelete(advancePath(at)));

export type LedgerStart = Schemas['LedgerStart'];
export type LedgerChart = Schemas['LedgerChart'];

/** The real accounts' trades of `symbol` and their average cost, for the chart (XY16). */
export const useLedgerChart = (symbol: string, adjusted: boolean, enabled: boolean) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'chart', symbol, adjusted],
    queryFn: get(
      `/chart?symbol=${encodeURIComponent(symbol)}&adjusted=${String(adjusted)}`,
      (b) => checked(b, 'accounts', 'chart') as LedgerChart,
    ),
    enabled,
  });

/** Where a Planner plan starts from the real portfolio (XY16): none picked is the ones that trade. */
export const ledgerStart = (accounts?: readonly number[]) =>
  get(
    `/start${accounts === undefined ? '' : `?${accounts.map((a) => `accounts=${String(a)}`).join('&')}`}`,
    (b) => checked(b, 'assets', 'start') as LedgerStart,
  )();

export const useLedgerTerms = () =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'terms'],
    queryFn: get('/terms', (b) => b as Record<string, LedgerTerms>),
  });

export const useSaveTargets = () =>
  useLedgerMutation(
    (to: { dimension: LedgerDimension; weights: Record<string, number>; active?: boolean }) =>
      apiPut(
        `/ledger/targets/${to.dimension}`,
        { weights: to.weights, active: to.active ?? true },
        () => undefined,
      ),
  );

export const useDeleteTargets = () =>
  useLedgerMutation((dimension: LedgerDimension) => apiDelete(`/ledger/targets/${dimension}`));

export const useSaveTerms = () =>
  useLedgerMutation(({ account, terms }: { account: number; terms: LedgerTermsIn }) =>
    apiPut(`/ledger/accounts/${String(account)}/terms`, terms, () => undefined),
  );

export const useSaveCarriedLoss = () =>
  useLedgerMutation((body: LedgerCarriedLoss) =>
    apiPut('/ledger/carried-loss', body, () => undefined),
  );

export type LedgerSecurity = Schemas['LedgerSecurity'];
export type LedgerIssuer = Schemas['IssuerIn'];

/** The confirmed ones only (no unit and no amount), kept in `useIssuerStore` for the Planner's
 *  requests. */
async function readIssuers() {
  const issuers = await get('/securities', (b) => b as Record<string, LedgerIssuer>)();
  useIssuerStore.setState({ issuers });
  return issuers;
}

/** Read again each time the Planner opens: it waits for the first answer, and says when it failed. */
export const useLedgerIssuers = () =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'issuers'],
    queryFn: readIssuers,
    refetchOnMount: 'always',
    retry: false,
  });

/** What the user says each symbol is to the tax (RM0); the others keep what they have. */
export const useSaveSecurities = () =>
  useLedgerMutation(
    async (body: Record<string, LedgerIssuer>) => {
      await apiPut('/ledger/securities', body, () => undefined);
      // The Planner's next plan counts it, however soon it runs; its page reads them again too.
      await readIssuers().catch(() => undefined);
    },
    { id: 'securities' }, // one after another, in the order of the changes
  );

export const useDeleteCarriedLoss = () =>
  useLedgerMutation(() => apiDelete('/ledger/carried-loss'));

/** The plan on the button's click: it reads, and changes nothing (no ledger read refreshed). */
export const usePlan = () =>
  useMutation({
    mutationFn: async (body: LedgerPlanIn) => {
      await savedNow(); // it reads the saved Settings › Portfolio and Tax
      return apiPost('/ledger/plan', body, (b) => checked(b, 'trades', 'plan') as LedgerPlan);
    },
  });

/* RM9 (ADR 0242): why each symbol was bought, the user's own rules, and what they said of a trade.
   Apart from the transactions, which Claude reads with XY16's switch on: it never reads these. */
export type LedgerTheses = Schemas['LedgerTheses'];
export type LedgerThesisIn = Schemas['LedgerThesisIn'];
export type LedgerRules = Schemas['LedgerRules'];
export type LedgerBroken = Schemas['LedgerBroken'];
type Answer = Schemas['LedgerAnswerIn'];
/** What is left out stays as it was saved. */
export type LedgerAnswerIn = Pick<Answer, 'account_id' | 'day' | 'symbol' | 'side'> &
  Partial<Pick<Answer, 'reason' | 'as_written'>>;
export type LedgerTradeIn = Schemas['LedgerTradeIn'];

export const useLedgerTheses = (months: number) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'theses', months],
    queryFn: withSettings('/theses', (b) => checked(b, 'symbols', 'theses') as LedgerTheses),
  });

/** The held symbols whose thesis is due a look; `today` asks again on another day. */
export const useLedgerReviews = (today: string) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'reviews', today],
    queryFn: get('/reviews', list<Schemas['LedgerReview']>('reviews')),
  });

const thesisPath = (symbol: string) => `/ledger/theses/${encodeURIComponent(symbol)}`;

export const useWriteThesis = () =>
  useLedgerMutation(async ({ symbol, thesis }: { symbol: string; thesis: LedgerThesisIn }) => {
    await savedNow(); // a review with no day is Settings' months on
    return apiPost(thesisPath(symbol), thesis, () => undefined);
  });

export const useDeleteThesis = () =>
  useLedgerMutation((symbol: string) => apiDelete(thesisPath(symbol)));

export const useLedgerRules = (asked: Pick<DecisionsAsked, 'currency' | 'index'>) => {
  const query = queryOf(asked);
  return useQuery({
    queryKey: [...LEDGER_KEY, 'rules', query],
    queryFn: get(`/rules?${query}`, (b) => checked(b, 'rules', 'rules') as LedgerRules),
    placeholderData: keepPreviousData,
  });
};

/** A change of what is said, not of the ledger: it waits for `reads` and refreshes no other. */
function useWords<A>(fn: (arg: A) => Promise<unknown>, reads: string[]) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSettled: settled(() =>
      Promise.all(reads.map((r) => client.invalidateQueries({ queryKey: [...LEDGER_KEY, r] }))),
    ),
  });
}

export const useSaveRule = () =>
  useWords(
    ({ rule, value }: { rule: LedgerBroken['rule']; value: number | null }) =>
      apiPut(`/ledger/rules/${rule}`, { value }, () => undefined),
    ['rules'],
  );

export const useSaveAnswer = () =>
  useWords(
    (body: LedgerAnswerIn) => apiPut('/ledger/answers', body, () => undefined),
    ['rules', 'sales'],
  );

/** The rules a trade not saved yet would break; `thesis`: one is written with it. None while it is
 *  not complete, or refused (saving it says why). Its key is not the ledger's: a saved trade is not
 *  asked about again on top of itself. */
export const useRuleCheck = (
  transaction: LedgerTransactionIn | null,
  thesis = false,
  /** The saved one it changes; 0: a new one. */
  instead = 0,
): readonly LedgerBroken[] => {
  const { data } = useQuery({
    queryKey: ['rule-check', transaction, thesis, instead],
    queryFn: () =>
      apiPost('/ledger/rules/check', { transaction, thesis, instead }, list<LedgerBroken>('rules')),
    enabled: transaction !== null,
    placeholderData: keepPreviousData,
    retry: false,
    gcTime: 0,
  });
  return transaction === null ? [] : (data ?? []);
};

/** What was said of the trades: the form that changes one starts from it (UI2). */
export const useLedgerAnswers = (enabled: boolean) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'answers'],
    queryFn: get('/answers', list<Schemas['LedgerSaid']>('answers')),
    enabled,
  });

/** A buy or a sale with the words typed with it, in one request. */
export const useAddTrade = () =>
  useLedgerMutation(async (body: LedgerTradeIn) => {
    await savedNow();
    return apiPost(
      '/ledger/trades',
      body,
      (b) => checked(b, 'id', 'transaction') as LedgerTransaction,
    );
  });

/* RM10 (ADR 0244): the employer's shares, beside the ledger and in no account of it. Claude never
   reads them. */
export type LedgerEmployer = Schemas['LedgerEmployer'];
export type LedgerAward = Schemas['LedgerAward'];
export type LedgerAwardIn = Schemas['LedgerAwardIn'];
export type LedgerProposedAwards = Schemas['LedgerProposedAwards'];

export const useLedgerEmployer = (settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'employer', settings],
    queryFn: withSettings('/employer', (b) => checked(b, 'awards', 'employer') as LedgerEmployer),
    retry: false, // its refusal is the answer
  });

/** The awards the Equity tab's form had by today, for the user to choose from: none is written. */
export const useProposedAwards = (form: EquityPlanRequest | string) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'proposed-awards', form],
    queryFn: () =>
      apiPost(
        '/ledger/awards/proposed',
        form,
        (b) => checked(b, 'awards', 'proposal') as LedgerProposedAwards,
      ),
    enabled: typeof form !== 'string',
    retry: false,
  });

export const useAddAwards = () =>
  useLedgerMutation((awards: LedgerAwardIn[]) =>
    apiPost('/ledger/awards', awards, () => undefined),
  );

export const useSaveAward = () =>
  useLedgerMutation(({ id, award }: { id: number; award: LedgerAwardIn }) =>
    apiPut(`/ledger/awards/${String(id)}`, award, () => undefined),
  );

export const useDeleteAward = () =>
  useLedgerMutation((id: number) => apiDelete(`/ledger/awards/${String(id)}`));

/* RM10 (ADR 0244): the dated goals. Claude never reads them. */
export type LedgerGoals = Schemas['LedgerGoals'];
export type LedgerGoal = Schemas['LedgerGoal'];
export type LedgerGoalIn = Schemas['LedgerGoalIn'];

export const useLedgerGoals = (settings: unknown, every: number | false = false) =>
  useQuery({
    refetchInterval: every,
    queryKey: [...LEDGER_KEY, 'goals', settings],
    queryFn: withSettings('/goals', (b) => checked(b, 'goals', 'goals') as LedgerGoals),
    placeholderData: keepPreviousData,
    retry: false, // its refusal is the answer
  });

/** What a goal's accounts leave on the way to its day (RM11), by history or with the lower mean. */
export const useLedgerGoalPath = (id: number, cautious: boolean, settings: unknown) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'goal path', id, cautious, settings],
    queryFn: withSettings(
      `/goals/${String(id)}/path?cautious=${String(cautious)}`,
      (b) => checked(b, 'days', 'way to the goal') as Schemas['LedgerGoalPath'],
    ),
    // No placeholder: the other growth's way would stand under this one's name.
    retry: false,
  });

/** Adds a goal, or saves it in place of the one of `id`. */
export const useSaveGoal = () =>
  useLedgerMutation(({ id, goal }: { id: number | null; goal: LedgerGoalIn }) =>
    id === null
      ? apiPost('/ledger/goals', goal, () => undefined)
      : apiPut(`/ledger/goals/${String(id)}`, goal, () => undefined),
  );

export const useDeleteGoal = () =>
  useLedgerMutation((id: number) => apiDelete(`/ledger/goals/${String(id)}`));

// DH4: the net worth, and what is owned and owed outside the accounts.

export type LedgerNetWorth = Schemas['LedgerNetWorth'];
export type LedgerNetWorthIn = Schemas['LedgerNetWorthIn'];
export type LedgerAsset = Schemas['LedgerAsset'];
export type LedgerAssetIn = Schemas['LedgerAssetIn'];
export type LedgerLoan = Schemas['LedgerLoan'];
export type LedgerLoanIn = Schemas['LedgerLoanIn'];
export type LedgerDayAmount = Schemas['LedgerDayAmount'];

/** Every part of the net worth by day; `body` names the Planner's apartment and its request. */
export const readNetWorth = (body: LedgerNetWorthIn) =>
  apiPost('/ledger/net-worth', body, (b) => checked(b, 'parts', 'net worth') as LedgerNetWorth);

/** Adds an asset, or saves it in place of the one of `id`. */
export const useSaveAsset = () =>
  useLedgerMutation(({ id, asset }: { id: number | null; asset: LedgerAssetIn }) =>
    id === null
      ? apiPost('/ledger/assets', asset, () => undefined)
      : apiPut(`/ledger/assets/${String(id)}`, asset, () => undefined),
  );

export const useDeleteAsset = () =>
  useLedgerMutation((id: number) => apiDelete(`/ledger/assets/${String(id)}`));

/** Adds a loan, or saves it in place of the one of `id`. */
export const useSaveLoan = () =>
  useLedgerMutation(({ id, loan }: { id: number | null; loan: LedgerLoanIn }) =>
    id === null
      ? apiPost('/ledger/loans', loan, () => undefined)
      : apiPut(`/ledger/loans/${String(id)}`, loan, () => undefined),
  );

export const useDeleteLoan = () =>
  useLedgerMutation((id: number) => apiDelete(`/ledger/loans/${String(id)}`));

/** The bank's balances of the mortgage of one of the Planner's apartments. */
export const useSaveMortgage = () =>
  useLedgerMutation((body: Schemas['LedgerMortgageIn']) =>
    apiPut('/ledger/mortgage', body, () => undefined),
  );
