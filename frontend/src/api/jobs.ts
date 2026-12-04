import { apiDelete, apiGet, apiPost } from './client.ts';
import type { components } from './schema.ts';

type JobOut = components['schemas']['JobOut'];

/** How far a background run is: the share done, and an estimate of the time left once known. */
export interface JobProgress {
  donePct: number;
  leftSeconds: number | null;
}

/** Watching a run: its progress as it moves, and a signal that stops it. */
export interface JobWatch {
  onProgress?: (progress: JobProgress) => void;
  signal?: AbortSignal;
}

/** How often the run is asked how far it is, in ms. */
export const POLL_MS = 400;

function parseJob(body: unknown): JobOut {
  const job = body as Partial<JobOut> | null;
  if (typeof job?.id !== 'string' || typeof job.state !== 'string') {
    throw new Error('Unexpected /api/planner/jobs response');
  }
  return job as JobOut;
}

const wait = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve) => {
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener('abort', () => {
      clearTimeout(timer);
      resolve();
    });
  });

const stopped = () => new DOMException('The run was stopped', 'AbortError');

/** True for the error a stopped run rejects with. */
export const isStopped = (cause: unknown) =>
  cause instanceof DOMException && cause.name === 'AbortError';

/**
 * Start a long Planner run in the background (M8, ADR 0102), report its progress, and resolve
 * with its result, or reject as the synchronous endpoint would. Aborting stops the run on the
 * server and rejects with an `AbortError`.
 */
export async function runJob<T>(
  start: string,
  request: unknown,
  result: string,
  parse: (body: unknown) => T,
  { onProgress, signal }: JobWatch = {},
): Promise<T> {
  let job = await apiPost(start, request, parseJob, { signal: signal ?? null });
  while (job.state === 'running') {
    await wait(POLL_MS, signal);
    if (signal?.aborted === true) {
      await apiDelete(`/planner/jobs/${job.id}`).catch(() => undefined);
      throw stopped();
    }
    job = await apiGet(`/planner/jobs/${job.id}`, parseJob);
    onProgress?.({ donePct: job.done_pct, leftSeconds: job.left_seconds ?? null });
  }
  if (job.state === 'cancelled') throw stopped();
  return apiGet(`${result}/${job.id}`, parse);
}
