import { isRecord } from './client.ts';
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
