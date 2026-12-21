import { keepPreviousData, useQuery } from '@tanstack/react-query';

import type { FamilyParams } from './calc.ts';
import { ApiError, apiGet, fieldsOf, isRecord, type Schemas } from './client.ts';
import { runJob, type JobWatch } from './jobs.ts';

/**
 * Sector research (E2, ADR 0067): returns by sector and period, each symbol against its
 * reference, and one pair's relative strength bar by bar. The groups come from the backend (the
 * universe's sectors): nothing here lists a sector or a symbol.
 */

export type Basis = Schemas['SectorReturns']['basis'];
/** Bars of the relative strength's trend where the page does not let it be chosen. */
export const TREND_WINDOW = 63;
export type Trend = 'up' | 'down' | 'flat';

export interface ReturnRow {
  symbol: string;
  display: string;
  name: string;
  /** Its last daily bar: the returns are as of it. */
  last: string | null;
  /** By period, as a fraction; null where its history does not reach the period's start. */
  returns: Record<string, number | null>;
  /** Its return less its reference's; null without a reference. */
  relative: Record<string, number | null> | null;
  /** The fitted change of its relative strength over the window. */
  trend: number | null;
  direction: Trend | null;
}

export interface SectorGroup {
  name: string;
  benchmark: ReturnRow | null;
  members: ReturnRow[];
  /** The benchmark is an index: members are set against it by price return on both sides. */
  priceOnly: boolean;
}

export interface SectorReturns {
  periods: string[];
  window: number;
  market: ReturnRow | null;
  groups: SectorGroup[];
  /** Symbols whose daily bars are still downloading. */
  missing: string[];
  /** Symbols with no bars and none coming (the download failed). */
  failed: string[];
}

const text = (v: unknown): string => (typeof v === 'string' ? v : '');
const textOrNull = (v: unknown): string | null => (typeof v === 'string' ? v : null);
const numOrNull = (v: unknown): number | null => (typeof v === 'number' ? v : null);
const TRENDS: readonly Trend[] = ['up', 'down', 'flat'];
const trendOrNull = (v: unknown): Trend | null => TRENDS.find((t) => t === v) ?? null;

function numbers(value: unknown): Record<string, number | null> | null {
  if (!isRecord(value)) return null;
  return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, numOrNull(v)]));
}

function parseRow(value: unknown): ReturnRow | null {
  if (!isRecord(value)) return null;
  const field = fieldsOf<Schemas['ReturnRow']>(value);
  return {
    symbol: text(field('symbol')),
    display: text(field('display')),
    name: text(field('name')),
    last: textOrNull(field('last')),
    returns: numbers(field('returns')) ?? {},
    relative: numbers(field('relative')),
    trend: numOrNull(field('trend')),
    direction: trendOrNull(field('direction')),
  };
}

const rows = (value: unknown): ReturnRow[] =>
  Array.isArray(value) ? value.map(parseRow).filter((r) => r !== null) : [];

export function parseSectorReturns(body: unknown): SectorReturns {
  if (!isRecord(body) || !Array.isArray(body['groups'])) {
    throw new Error('Unexpected /api/sectors/returns response');
  }
  const field = fieldsOf<Schemas['SectorReturns']>(body);
  const periods = field('periods');
  return {
    periods: Array.isArray(periods) ? periods.map(text) : [],
    window: numOrNull(field('window')) ?? 0,
    market: parseRow(field('market')),
    groups: (body['groups'] as unknown[]).filter(isRecord).map((item) => {
      const group = fieldsOf<Schemas['SectorGroup']>(item);
      return {
        name: text(group('name')),
        benchmark: parseRow(group('benchmark')),
        members: rows(group('members')),
        priceOnly: group('price_only') === true,
      };
    }),
    missing: strings(field('missing')),
    failed: strings(field('failed')),
  };
}

/** The heatmap's numbers; asked again every few seconds while a symbol is still downloading. */
export function useSectorReturns(basis: Basis, window: number) {
  return useQuery({
    queryKey: ['sectors', 'returns', basis, window],
    queryFn: ({ signal }) =>
      apiGet(
        `/sectors/returns?${new URLSearchParams({ basis, window: String(window) }).toString()}`,
        parseSectorReturns,
        { signal },
      ),
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    refetchInterval: (query) => whileMissing(query.state.data?.missing),
  });
}

export interface Strength {
  symbol: string;
  benchmark: string;
  /** 'price' whatever was asked when either side is an index. */
  basis: Basis;
  window: number;
  /** Two currencies: both were taken to US dollars. */
  inDollars: boolean;
  /** The days both have, 'YYYY-MM-DD'. */
  time: string[];
  /** 100 at the first day. */
  rs: (number | null)[];
  trend: (number | null)[];
  direction: Trend | null;
}

export function parseStrength(body: unknown): Strength {
  if (!isRecord(body) || !Array.isArray(body['time']) || !Array.isArray(body['rs'])) {
    throw new Error('Unexpected /api/sectors/strength response');
  }
  const field = fieldsOf<Schemas['StrengthResponse']>(body);
  const trend = field('trend');
  return {
    symbol: text(field('symbol')),
    benchmark: text(field('benchmark')),
    basis: field('basis') === 'price' ? 'price' : 'total',
    window: numOrNull(field('window')) ?? 0,
    inDollars: field('in_dollars') === true,
    time: (body['time'] as unknown[]).map(text),
    rs: (body['rs'] as unknown[]).map(numOrNull),
    trend: Array.isArray(trend) ? trend.map(numOrNull) : [],
    direction: trendOrNull(field('direction')),
  };
}

export interface StrengthQuery {
  symbol: string;
  /** '' for the symbol's own reference (its sector's ETF, or the market). */
  benchmark: string;
  basis: Basis;
  window: number;
  /** Rebase at the first day from it; '' for the whole history. */
  since: string;
}

/** One symbol against a benchmark, bar by bar. */
export function useStrength(query: StrengthQuery) {
  const { symbol, benchmark, basis, window, since } = query;
  return useQuery({
    queryKey: ['sectors', 'strength', symbol, benchmark, basis, window, since],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ symbol, basis, window: String(window) });
      if (benchmark !== '') params.set('benchmark', benchmark);
      if (since !== '') params.set('since', since);
      return apiGet(`/sectors/strength?${params.toString()}`, parseStrength, { signal });
    },
    enabled: symbol !== '',
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    retry: false,
    // 503: a side's bars (or the exchange rate's) are still downloading; ask again by itself.
    refetchInterval: (q) =>
      q.state.error instanceof ApiError && q.state.error.status === 503 ? 3000 : false,
  });
}

/* ---------------------------------------------------------------- E3 (ADR 0068) */

export interface Named {
  symbol: string;
  display: string;
}

function parseNamed(value: unknown): Named[] {
  return Array.isArray(value)
    ? value
        .filter(isRecord)
        .map((s) => ({ symbol: text(s['symbol']), display: text(s['display']) }))
    : [];
}

const strings = (v: unknown): string[] => (Array.isArray(v) ? v.map(text) : []);
const numbersOrNull = (v: unknown): (number | null)[] => (Array.isArray(v) ? v.map(numOrNull) : []);

export interface Correlation {
  /** 'price' whatever was asked when the set holds an index. */
  basis: Basis;
  window: number;
  symbols: Named[];
  /** Days every symbol has, of those read. */
  days: number;
  asOf: string | null;
  /** By row and column, in `symbols` order; null without a value. */
  matrix: (number | null)[][];
  /** The set mixes exchanges whose closes are hours apart. */
  asynchronous: boolean;
  /** The set holds members chosen today. */
  survivorship: boolean;
  pair: { a: string; b: string; time: string[]; rho: (number | null)[] } | null;
  missing: string[];
  failed: string[];
}

export function parseCorrelation(body: unknown): Correlation {
  if (!isRecord(body) || !Array.isArray(body['matrix'])) {
    throw new Error('Unexpected /api/sectors/correlation response');
  }
  const field = fieldsOf<Schemas['CorrelationResponse']>(body);
  const pair = field('pair');
  return {
    basis: field('basis') === 'price' ? 'price' : 'total',
    window: numOrNull(field('window')) ?? 0,
    symbols: parseNamed(field('symbols')),
    days: numOrNull(field('days')) ?? 0,
    asOf: textOrNull(field('as_of')),
    matrix: (body['matrix'] as unknown[]).map(numbersOrNull),
    asynchronous: field('asynchronous') === true,
    survivorship: field('survivorship') === true,
    pair: isRecord(pair)
      ? {
          a: text(pair['a']),
          b: text(pair['b']),
          time: strings(pair['time']),
          rho: numbersOrNull(pair['rho']),
        }
      : null,
    missing: strings(field('missing')),
    failed: strings(field('failed')),
  };
}

/** Fast while a symbol of the answer is still downloading, slow otherwise. */
const whileMissing = (missing: readonly string[] | undefined) =>
  (missing?.length ?? 0) > 0 ? 3000 : 5 * 60_000;

export interface CorrelationQuery {
  /** '' for the sector ETFs and the market; else a group's benchmark and members. */
  group: string;
  window: number;
  basis: Basis;
  /** Add the other markets' indices to the sector set. */
  others: boolean;
  /** A pair of the set for its value at every day; null: the matrix alone. */
  pair: readonly [string, string] | null;
}

export function useCorrelation({ group, window, basis, others, pair }: CorrelationQuery) {
  return useQuery({
    queryKey: ['sectors', 'correlation', group, window, basis, others, pair],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ window: String(window), basis });
      if (group !== '') params.set('group', group);
      else if (others) params.set('tel_aviv', 'true');
      if (pair !== null) {
        params.set('a', pair[0]);
        params.set('b', pair[1]);
      }
      return apiGet(`/sectors/correlation?${params.toString()}`, parseCorrelation, { signal });
    },
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    retry: false,
    refetchInterval: (query) => whileMissing(query.state.data?.missing),
  });
}

export type Quadrant = NonNullable<Schemas['RotationPoint']['quadrant']>;
const QUADRANTS: readonly Quadrant[] = ['leading', 'weakening', 'lagging', 'improving'];

export interface RotationPoint extends Named {
  /** Relative strength and relative momentum, around 100. */
  x: number | null;
  y: number | null;
  quadrant: Quadrant | null;
  /** Oldest first, ending at the last bar. */
  trail: { time: string; x: number; y: number }[];
  /** Its last day, when that is long before the benchmark's: no place on the map. */
  stopped: string | null;
}

export interface Rotation {
  benchmark: Named | null;
  /** 'price' whatever was asked against an index. */
  basis: Basis;
  strength: number;
  momentum: number;
  step: number;
  /** Points of a full trail. */
  trail: number;
  points: RotationPoint[];
  /** Distances from 100 are in each symbol's own typical one-day moves (LK5). */
  normalized: boolean;
  /** Symbols in another currency, by display name: taken to dollars. */
  converted: string[];
  survivorship: boolean;
  missing: string[];
  failed: string[];
}

export function parseRotation(body: unknown): Rotation {
  if (!isRecord(body) || !Array.isArray(body['points'])) {
    throw new Error('Unexpected /api/sectors/rotation response');
  }
  const field = fieldsOf<Schemas['RotationResponse']>(body);
  return {
    benchmark: parseNamed([field('benchmark')])[0] ?? null,
    basis: field('basis') === 'price' ? 'price' : 'total',
    strength: numOrNull(field('strength')) ?? 0,
    momentum: numOrNull(field('momentum')) ?? 0,
    step: numOrNull(field('step')) ?? 0,
    trail: numOrNull(field('trail')) ?? 0,
    points: (body['points'] as unknown[]).filter(isRecord).map((item) => {
      const point = fieldsOf<Schemas['RotationPoint']>(item);
      const trail = point('trail');
      return {
        symbol: text(point('symbol')),
        display: text(point('display')),
        x: numOrNull(point('x')),
        y: numOrNull(point('y')),
        quadrant: QUADRANTS.find((q) => q === point('quadrant')) ?? null,
        trail: Array.isArray(trail)
          ? trail.filter(isRecord).map((p) => ({
              time: text(p['time']),
              x: numOrNull(p['x']) ?? Number.NaN,
              y: numOrNull(p['y']) ?? Number.NaN,
            }))
          : [],
        stopped: textOrNull(point('stopped')),
      };
    }),
    normalized: field('normalized') === true,
    converted: strings(field('converted')),
    survivorship: field('survivorship') === true,
    missing: strings(field('missing')),
    failed: strings(field('failed')),
  };
}

export interface RotationQuery {
  /** '' for the sector ETFs against the market; else a group's members against its benchmark. */
  group: string;
  /** One of the user's lists against the market, instead of a group (LK5). */
  watchlist: { name: string; symbols: readonly string[] } | undefined;
  normalized: boolean;
  strength: number;
  momentum: number;
  basis: Basis;
}

export function useRotation(query: RotationQuery) {
  const { group, watchlist, strength, momentum, basis, normalized } = query;
  return useQuery({
    queryKey: ['sectors', 'rotation', query], // a list's symbols are in it: an edit asks again
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({
        strength: String(strength),
        momentum: String(momentum),
        basis,
      });
      if (normalized) params.set('normalized', 'true');
      if (watchlist !== undefined) params.set('watchlist', watchlist.name);
      else if (group !== '') params.set('group', group);
      return apiGet(`/sectors/rotation?${params.toString()}`, parseRotation, { signal });
    },
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    refetchInterval: (query) => whileMissing(query.state.data?.missing),
  });
}

export interface Breadth {
  /** Members with bars. */
  members: number;
  /** Members with a bar and the average on the last day: what its share is a share of. */
  counted50: number;
  counted200: number;
  time: string[];
  /** Percent of the counted members above their average. */
  above50: (number | null)[];
  above200: (number | null)[];
  /** 0 on the first day shown. */
  advanceDecline: (number | null)[];
  missing: string[];
  failed: string[];
}

export function parseBreadth(body: unknown): Breadth {
  if (!isRecord(body) || !Array.isArray(body['time'])) {
    throw new Error('Unexpected /api/sectors/breadth response');
  }
  const field = fieldsOf<Schemas['BreadthResponse']>(body);
  return {
    members: numOrNull(field('members')) ?? 0,
    counted50: numOrNull(field('counted50')) ?? 0,
    counted200: numOrNull(field('counted200')) ?? 0,
    time: strings(field('time')),
    above50: numbersOrNull(field('above50')),
    above200: numbersOrNull(field('above200')),
    advanceDecline: numbersOrNull(field('advance_decline')),
    missing: strings(field('missing')),
    failed: strings(field('failed')),
  };
}

/** `group` '' for every US stock of the sectors; `years` back from the group's own last day. */
export function useBreadth(group: string, years: number) {
  return useQuery({
    queryKey: ['sectors', 'breadth', group, years],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ years: String(years) });
      if (group !== '') params.set('group', group);
      return apiGet(`/sectors/breadth?${params.toString()}`, parseBreadth, { signal });
    },
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    refetchInterval: (query) => whileMissing(query.state.data?.missing),
  });
}

/** Each stock's residual against SPY and its sector ETF (QB1, ADR 0142); `series` for `symbol`. */
export type Residuals = Schemas['ResidualsResponse'];
export type ResidualRow = Schemas['ResidualRow'];

/** The shape only (the numbers are the backend's, shown through `format`). */
export function parseResiduals(body: unknown): Residuals {
  if (!isRecord(body) || !Array.isArray(body['rows']) || !Array.isArray(body['missing'])) {
    throw new Error('Unexpected /api/sectors/residuals response');
  }
  return body as Residuals;
}

export interface ResidualsQuery {
  window: number;
  minHalfLife: number;
  maxHalfLife: number;
  /** The stock whose s-score and cumulative residual come back bar by bar; null for none. */
  symbol: string | null;
}

export function useResiduals({ window, minHalfLife, maxHalfLife, symbol }: ResidualsQuery) {
  return useQuery({
    queryKey: ['sectors', 'residuals', window, minHalfLife, maxHalfLife, symbol],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({
        window: String(window),
        min_half_life: String(minHalfLife),
        max_half_life: String(maxHalfLife),
      });
      if (symbol !== null) params.set('symbol', symbol);
      return apiGet(`/sectors/residuals?${params.toString()}`, parseResiduals, { signal });
    },
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    refetchInterval: (query) => whileMissing(query.state.data?.missing),
  });
}

/** The optimal weights of a set against 1/N (QB2a, ADR 0143): the frontier and six portfolios. */
export type Portfolio = Schemas['PortfolioResponse'];
export type PortfolioPoint = Schemas['PortfolioPoint'];
export type PortfolioName = PortfolioPoint['name'];
export type ConstrainedPoint = Schemas['ConstrainedPoint'];

/** The shape only (the numbers are the backend's, shown through `format`). */
export function parsePortfolio(body: unknown): Portfolio {
  if (!isRecord(body) || !Array.isArray(body['points']) || !Array.isArray(body['symbols'])) {
    throw new Error('Unexpected /api/sectors/portfolio response');
  }
  return body as Portfolio;
}

export interface PortfolioQuery {
  /** '' for the sector ETFs and the market; else a group's benchmark and members. */
  group: string;
  /** Add the other markets' indices to the sector set. */
  others: boolean;
  /** Settings › Quant's covariance window, estimator, EWMA decay, risk aversion and mean. */
  window: number;
  estimator: Portfolio['estimator'];
  lambda: number;
  riskAversion: number;
  mean: Portfolio['mean'];
  /** VaR's level, e.g. 0.95. */
  level: number;
  /** Settings › Quant's constraints (QB2b, ADR 0145). */
  limits: Limits;
}

/** The constrained portfolios' limits, as the API's query fields. */
export interface Limits {
  cap: number;
  l1_limit: number;
  l2: number;
  turnover_cost: number;
}

function limitParams(params: URLSearchParams, l: Limits) {
  params.set('cap', String(l.cap));
  params.set('l1_limit', String(l.l1_limit));
  params.set('l2', String(l.l2));
  params.set('turnover_cost', String(l.turnover_cost));
}

export function usePortfolio(q: PortfolioQuery) {
  return useQuery({
    queryKey: ['sectors', 'portfolio', q],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({
        window: String(q.window),
        estimator: q.estimator,
        ewma_lambda: String(q.lambda),
        risk_aversion: String(q.riskAversion),
        mean: q.mean,
        level: String(q.level),
      });
      limitParams(params, q.limits);
      if (q.group !== '') params.set('group', q.group);
      else if (q.others) params.set('tel_aviv', 'true');
      return apiGet(`/sectors/portfolio?${params.toString()}`, parsePortfolio, { signal });
    },
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    retry: false,
    refetchInterval: (query) => whileMissing(query.state.data?.missing),
  });
}

/** An ETF against the optimum of its parts (QB2b, ADR 0145). */
export type EtfLab = Schemas['EtfLabResponse'];
export type EtfLabRow = Schemas['LabRow'];
export type EtfLabGrid = Schemas['LabGrid'];
export type EtfMethod = EtfLabRow['method'];

/** The shape only (the numbers are the backend's, shown through `format`). */
export function parseEtfLab(body: unknown): EtfLab {
  if (!isRecord(body) || !Array.isArray(body['rows']) || !Array.isArray(body['sets'])) {
    throw new Error('Unexpected /api/sectors/etf-lab response');
  }
  return body as EtfLab;
}

export function parseEtfGrid(body: unknown): EtfLabGrid {
  if (!isRecord(body) || !Array.isArray(body['rows'])) {
    throw new Error('Unexpected /api/sectors/etf-lab/grid response');
  }
  return body as EtfLabGrid;
}

/** The ETF lab's request: the set and Settings › Quant's portfolio fields and limits. */
export interface EtfLabQuery extends Limits {
  /** Null: the first set the universe has. */
  set: string | null;
  window: number;
  estimator: Portfolio['estimator'];
  ewma_lambda: number;
  risk_aversion: number;
  mean: Portfolio['mean'];
}

export function useEtfLab(q: EtfLabQuery) {
  return useQuery({
    queryKey: ['sectors', 'etf-lab', q],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({
        window: String(q.window),
        estimator: q.estimator,
        ewma_lambda: String(q.ewma_lambda),
        risk_aversion: String(q.risk_aversion),
        mean: q.mean,
      });
      if (q.set !== null) params.set('set', q.set);
      limitParams(params, q);
      return apiGet(`/sectors/etf-lab?${params.toString()}`, parseEtfLab, { signal });
    },
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    retry: false,
    refetchInterval: (query) => whileMissing(query.state.data?.missing),
  });
}

/** Every setting of the set, in the background: each one a trial, the result kept; QB3: the
 *  tests on the family (Settings' fields that are not the default). */
export function runEtfGrid(
  q: EtfLabQuery & { family?: Partial<FamilyParams> },
  watch: JobWatch,
): Promise<EtfLabGrid> {
  return runJob('/sectors/etf-lab/grid/job', q, '/sectors/etf-lab/grid/jobs', parseEtfGrid, watch);
}
