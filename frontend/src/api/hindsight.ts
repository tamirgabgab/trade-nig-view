import { useQuery } from '@tanstack/react-query';

import { apiGet, apiPost, checked, isRecord } from './client.ts';
import { runJob, type JobWatch } from './jobs.ts';
import type { components } from './schema.ts';

type Schemas = components['schemas'];
export type HindsightRequest = Schemas['HindsightRequest'];
export type HindsightResult = Schemas['HindsightResponse'];
export type HindsightSide = Schemas['HindsightSide'];
export type HindsightAction = Schemas['ActionOut'];
export type HindsightStockRow = Schemas['StockOut'];
export type HindsightStep = Schemas['HindsightStep'];
export type HindsightLine = Schemas['LineOut'];
export type HindsightStretch = Schemas['StretchOut'];
/** What the net profit is cut by: the deposits, or a calendar period. */
export type HindsightCut = keyof Schemas['BetweenOut'];
/** What a comparison changes: what was known, how often, the inputs, or how the sum is put in. */
export type HindsightOf = Schemas['CompareRequest']['of'];
export type HindsightRow = Schemas['CompareRow'];
export type HindsightDeposits = Schemas['ScheduleOut'];
export type HindsightPeriods = Schemas['PeriodsResponse'];
export type HindsightPeriod = Schemas['PeriodOut'];
export type HindsightCell = Schemas['CellResponse'];
export type HindsightKnown = Schemas['KnownResponse'];
export type HindsightWay = Schemas['KnownWayOut'];
export type HindsightList = Schemas['PickListOut'];
export type HindsightFund = Schemas['FundResponse'];
type DepositsRequest = Schemas['DepositsIn'];

export function parseHindsight(body: unknown): HindsightResult {
  if (
    !isRecord(body) ||
    !isRecord(body['route']) ||
    !isRecord(body['even']) ||
    !isRecord(body['line']) ||
    !isRecord(body['between']) ||
    !['steps', 'stocks', 'actions', 'warnings', 'assumptions'].every((k) => Array.isArray(body[k]))
  ) {
    throw new Error('Unexpected /api/planner/hindsight response');
  }
  return body as unknown as HindsightResult;
}

/** The best route in the background, with its progress and a stop (MX3a). */
export const runHindsight = (request: HindsightRequest, watch?: JobWatch) =>
  runJob('/planner/hindsight/job', request, '/planner/hindsight/jobs', parseHindsight, watch);

/** One comparison of a run's plan in the background (MX5); each kind is a job of its own. */
export const compareHindsight = (request: HindsightRequest, of: HindsightOf, watch?: JobWatch) =>
  runJob(
    '/planner/hindsight/compare/job',
    { ...request, of },
    '/planner/hindsight/compare/jobs',
    (body) => checked(body, 'rows', '/api/planner/hindsight/compare')['rows'] as HindsightRow[],
    watch,
  );

/** A run's plan over other periods (MX6): every start by length, or its own length from each. */
export const hindsightPeriods = (
  request: HindsightRequest,
  of: HindsightPeriods['of'],
  watch?: JobWatch,
) =>
  runJob(
    '/planner/hindsight/periods/job',
    { ...request, of },
    '/planner/hindsight/periods/jobs',
    (body) =>
      checked(body, 'periods', '/api/planner/hindsight/periods') as unknown as HindsightPeriods,
    watch,
  );

/** One of those periods by itself: the plan `shift` months away, until a day. */
export const hindsightPeriod = (
  request: HindsightRequest,
  { shift, end }: Pick<HindsightPeriod, 'shift' | 'end'>,
  watch?: JobWatch,
) =>
  runJob(
    '/planner/hindsight/period/job',
    { ...request, shift, until: end },
    '/planner/hindsight/period/jobs',
    (body) => checked(body, 'timing', '/api/planner/hindsight/period') as unknown as HindsightCell,
    watch,
  );

/** What a run's days would have left somebody who did not know the future (MX7). */
export const hindsightKnown = (
  request: HindsightRequest,
  { months, cash }: { months: number; cash: boolean },
  watch?: JobWatch,
) =>
  runJob(
    '/planner/hindsight/known/job',
    { ...request, lookback_months: months, may_wait: cash },
    '/planner/hindsight/known/jobs',
    (body) => checked(body, 'ways', '/api/planner/hindsight/known') as unknown as HindsightKnown,
    watch,
  );

/** The run's deposits in a study fund first, beside the account alone (MX9). */
export const hindsightFund = (
  request: HindsightRequest,
  fund: Omit<Schemas['VehicleIn'], 'gains_pct'>, // its tax: none within the ceiling
  watch?: JobWatch,
) =>
  runJob(
    '/planner/hindsight/fund/job',
    { ...request, fund },
    '/planner/hindsight/fund/jobs',
    (body) => checked(body, 'both', '/api/planner/hindsight/fund') as unknown as HindsightFund,
    watch,
  );

/** The lists the stocks may be picked from (MX7): today's indexes, and whole ETFs. */
export const useHindsightLists = () =>
  useQuery({
    queryKey: ['planner', 'hindsight', 'lists'],
    queryFn: ({ signal }) =>
      apiGet(
        '/planner/hindsight/lists',
        (body) => {
          if (!Array.isArray(body)) throw new Error('Unexpected /api/planner/hindsight/lists');
          return body as HindsightList[];
        },
        { signal },
      ),
    staleTime: Infinity,
  });

/** Every deposit a form asks for, before a run (MX5), until today at the latest. */
export const hindsightDeposits = (request: DepositsRequest, signal: AbortSignal) =>
  apiPost(
    '/planner/hindsight/deposits',
    request,
    (body) =>
      checked(body, 'dates', '/api/planner/hindsight/deposits') as unknown as HindsightDeposits,
    { signal },
  );
