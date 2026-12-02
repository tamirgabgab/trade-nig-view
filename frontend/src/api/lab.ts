import { keepPreviousData, useQueries, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiGet, apiPost, fieldsOf, isRecord, type Schemas } from './client.ts';
import type { Params } from './indicators.ts';
import { newestData } from './newestData.ts';

/**
 * The learn lab (P2a): indicators and event studies on a synthetic or a real series, all
 * computed by the backend's one implementation (`POST /api/learn/lab`).
 */

export const SCENARIOS = [
  { id: 'random_walk', label: 'Random walk', hint: 'No edge for any rule: the null hypothesis' },
  { id: 'uptrend', label: 'Uptrend', hint: 'A steady drift up' },
  { id: 'range', label: 'Range', hint: 'Mean-reverting: prices pulled back to 100' },
  { id: 'reversal', label: 'Reversal', hint: 'Up for half the bars, then down' },
  { id: 'shock', label: 'Shock', hint: 'A random walk with one −15 % gap' },
  { id: 'volatility_regime', label: 'Volatility regime', hint: 'Calm, then 3.75 times wilder' },
  {
    id: 'accumulation',
    label: 'Accumulation',
    hint: 'Cycles: volume favours up bars before a rise and down bars before a fall',
  },
  {
    id: 'regimes',
    label: 'Regimes',
    hint: 'Momentum (returns follow each other) for half the bars, then mean reversion',
  },
] as const;
export type Scenario = (typeof SCENARIOS)[number]['id'];

/** Daily bars, or hourly bars in sessions (VWAP). */
export type LabInterval = '1D' | '1h';

export type LabSource =
  | { kind: 'synthetic'; scenario: Scenario; seed: number; bars: number; interval: LabInterval }
  | { kind: 'symbol'; symbol: string; bars: number; interval: LabInterval };

export interface LabIndicator {
  id: string;
  params: Params;
}

/** `ago`: the series that many bars earlier (e.g. OBV 20 bars ago). */
export type Operand =
  | { indicator: number; output: string; ago?: number }
  | { price: 'open' | 'high' | 'low' | 'close'; ago?: number }
  | { value: number };

export type Op = 'lt' | 'gt' | 'crosses_above' | 'crosses_below';

export interface Condition {
  left: Operand;
  op: Op;
  right: Operand;
}

export interface LabRequest {
  source: LabSource;
  indicators: LabIndicator[];
  conditions: Condition[];
  horizon: number;
}

export interface Stats {
  n: number;
  mean: number | null;
  median: number | null;
  std: number | null;
  hitRate: number | null;
}

export interface Study {
  horizon: number;
  events: Stats;
  baseline: Stats;
  edge: number | null;
  se: number | null;
  tStat: number | null;
  ci95: [number | null, number | null];
  histogram: { edges: number[]; events: number[]; baseline: number[] };
  eventIndex: number[];
}

export interface LabIndicatorResult {
  id: string;
  params: Params;
  outputs: Record<string, (number | null)[]>;
  displayShift: number;
}

export interface LabResult {
  time: (string | number)[];
  open: number[];
  high: number[];
  low: number[];
  close: number[];
  volume: number[];
  indicators: LabIndicatorResult[];
  study: Study | null;
}

const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null);
const nums = (v: unknown): number[] =>
  Array.isArray(v) ? (v as unknown[]).map((x) => num(x) ?? Number.NaN) : [];
const maybeNums = (v: unknown): (number | null)[] =>
  Array.isArray(v) ? (v as unknown[]).map(num) : [];

function parseStats(v: unknown): Stats {
  const f = fieldsOf<Schemas['StatsBlock']>(isRecord(v) ? v : {});
  return {
    n: num(f('n')) ?? 0,
    mean: num(f('mean')),
    median: num(f('median')),
    std: num(f('std')),
    hitRate: num(f('hit_rate')),
  };
}

function parseStudy(v: unknown): Study | null {
  if (!isRecord(v)) return null;
  const f = fieldsOf<Schemas['LabStudy']>(v);
  const histogram = f('histogram');
  const h = fieldsOf<Schemas['Histogram']>(isRecord(histogram) ? histogram : {});
  const ci = f('ci95');
  const bounds = Array.isArray(ci) ? (ci as unknown[]) : [];
  return {
    horizon: num(f('horizon')) ?? 0,
    events: parseStats(f('events')),
    baseline: parseStats(f('baseline')),
    edge: num(f('edge')),
    se: num(f('se')),
    tStat: num(f('t_stat')),
    ci95: [num(bounds[0]), num(bounds[1])],
    histogram: {
      edges: nums(h('edges')),
      events: nums(h('events')),
      baseline: nums(h('baseline')),
    },
    eventIndex: nums(f('event_index')),
  };
}

function parseLab(body: unknown): LabResult {
  if (!isRecord(body)) throw new Error('Unexpected lab response');
  const f = fieldsOf<Schemas['LabResponse']>(body);
  const time = f('time');
  if (!Array.isArray(time)) throw new Error('Unexpected lab response');
  const indicators = f('indicators');
  return {
    time: (time as unknown[]).filter(
      (t): t is string | number => typeof t === 'string' || typeof t === 'number',
    ),
    open: nums(f('open')),
    high: nums(f('high')),
    low: nums(f('low')),
    close: nums(f('close')),
    volume: nums(f('volume')),
    indicators: (Array.isArray(indicators) ? (indicators as unknown[]) : []).flatMap((item) => {
      if (!isRecord(item)) return [];
      const g = fieldsOf<Schemas['LabIndicatorResult']>(item);
      const id = g('id');
      const outputs = g('outputs');
      const params = g('params');
      if (typeof id !== 'string') return [];
      return [
        {
          id,
          params: (isRecord(params) ? params : {}) as Params,
          outputs: Object.fromEntries(
            Object.entries(isRecord(outputs) ? outputs : {}).map(([k, v]) => [k, maybeNums(v)]),
          ),
          displayShift: num(g('display_shift')) ?? 0,
        },
      ];
    }),
    study: parseStudy(f('study')),
  };
}

/** Run the lab; the previous result stays while a new one loads (sliders do not blink). */
export function useLab(request: LabRequest | null) {
  return useQuery({
    queryKey: ['lab', request],
    enabled: request !== null,
    queryFn: ({ signal }) => apiPost('/learn/lab', request, parseLab, { signal }),
    placeholderData: keepPreviousData,
    staleTime: 5 * 60_000,
  });
}

/** The same lab but for its source (a combination's rule, on another series). */
const sameRule = (a: LabRequest, b: LabRequest) =>
  JSON.stringify({ ...a, source: null }) === JSON.stringify({ ...b, source: null });

/** Several labs at once (a combination's rules, each alone); each one's last result stays while
 *  its next one loads. They share `useLab`'s cache. */
export function useLabs(requests: readonly LabRequest[]) {
  const client = useQueryClient();
  return useQueries({
    queries: requests.map((request) => ({
      queryKey: ['lab', request],
      queryFn: ({ signal }: { signal: AbortSignal }) =>
        apiPost('/learn/lab', request, parseLab, { signal }),
      placeholderData: () =>
        newestData(client, ['lab'], (key) => {
          const asked = key[1] as LabRequest | null;
          return asked !== null && sameRule(asked, request);
        }) as LabResult | undefined,
      staleTime: 5 * 60_000,
    })),
  });
}

export interface LearnEntry {
  slug: string;
  title: string;
  kind: 'indicator' | 'concept' | 'guide';
  category: string | null;
  /** The category's name in the UI; null for concept and guide pages. */
  categoryLabel: string | null;
  indicatorId: string | null;
}

function parseIndex(body: unknown): LearnEntry[] {
  if (!isRecord(body) || !Array.isArray(body['pages'])) throw new Error('Unexpected learn index');
  return (body['pages'] as unknown[]).flatMap((p) => {
    if (!isRecord(p)) return [];
    const f = fieldsOf<Schemas['LearnIndexEntry']>(p);
    const slug = f('slug');
    const title = f('title');
    const category = f('category');
    const categoryLabel = f('category_label');
    const indicatorId = f('indicator_id');
    const kind = f('kind');
    if (typeof slug !== 'string' || typeof title !== 'string') return [];
    return [
      {
        slug,
        title,
        kind: kind === 'concept' || kind === 'guide' ? kind : 'indicator',
        category: typeof category === 'string' ? category : null,
        categoryLabel: typeof categoryLabel === 'string' ? categoryLabel : null,
        indicatorId: typeof indicatorId === 'string' ? indicatorId : null,
      },
    ];
  });
}

/** Every learn page (indicators, concepts and the guide's chapters), for the index and the palette. */
export function useLearnIndex() {
  return useQuery({
    queryKey: ['learn-index'],
    queryFn: ({ signal }) => apiGet('/learn', parseIndex, { signal }),
    staleTime: Infinity,
  });
}
