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
  /** Called once as it ends: true with its result, false stopped or failed (UX6). */
  onEnd?: (ok: boolean) => void;
}

/** How often the run is asked how far it is, in ms. */
const POLL_MS = 400;

function parseJob(body: unknown): JobOut {
  const job = body as Partial<JobOut> | null;
  if (typeof job?.id !== 'string' || typeof job.state !== 'string') {
    throw new Error('Unexpected /api/planner/jobs response');
  }
  return job as JobOut;
}

const wait = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve) => {
    if (signal?.aborted === true) {
      resolve();
      return;
    }
    const stop = () => {
      clearTimeout(timer);
      resolve();
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', stop);
      resolve();
    }, ms);
    signal?.addEventListener('abort', stop, { once: true });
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
  watch: JobWatch = {},
): Promise<T> {
  try {
    const out = await follow(start, request, result, parse, watch);
    watch.onEnd?.(true);
    return out;
  } catch (cause) {
    watch.onEnd?.(false);
    throw cause;
  }
}

async function follow<T>(
  start: string,
  request: unknown,
  result: string,
  parse: (body: unknown) => T,
  { onProgress, signal }: JobWatch,
): Promise<T> {
  // Not aborted with the request: a job the server started must be stopped by its id.
  let job = await apiPost(start, request, parseJob);
  const stop = async () => {
    await apiDelete(`/planner/jobs/${job.id}`).catch(() => undefined);
    return stopped();
  };
  while (job.state === 'running') {
    await wait(POLL_MS, signal);
    if (signal?.aborted === true) throw await stop();
    job = await apiGet(`/planner/jobs/${job.id}`, parseJob);
    onProgress?.({ donePct: job.done_pct, leftSeconds: job.left_seconds ?? null });
  }
  // Cancel pressed as the run ended: the results on screen stay.
  if (job.state === 'cancelled' || signal?.aborted === true) throw stopped();
  return apiGet(`${result}/${job.id}`, parse);
}
