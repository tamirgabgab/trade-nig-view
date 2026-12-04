import { stubApi, jsonResponse } from '../test/render.tsx';
import { ApiError } from './client.ts';
import { isStopped, runJob, type JobProgress } from './jobs.ts';

const job = (state: string, done: number, left: number | null = null) => ({
  id: 'j1',
  state,
  done_pct: done,
  left_seconds: left,
});

describe('runJob', () => {
  it('reports the progress until the run ends, then reads its result', async () => {
    const states = [job('running', 40, 3), job('done', 100)];
    stubApi({
      '/api/run/job': { body: job('running', 0) },
      '/api/planner/jobs/j1': () => jsonResponse(states.shift()),
      '/api/run/jobs/j1': { body: { answer: 42 } },
    });
    const seen: JobProgress[] = [];
    const got = await runJob('/run/job', {}, '/run/jobs', (body) => body, {
      onProgress: (progress) => seen.push(progress),
    });
    expect(got).toEqual({ answer: 42 });
    expect(seen).toEqual([
      { donePct: 40, leftSeconds: 3 },
      { donePct: 100, leftSeconds: null },
    ]);
  });

  it('rejects with the problem the run ended on', async () => {
    stubApi({
      '/api/run/job': { body: job('failed', 10) },
      '/api/run/jobs/j1': { status: 422, body: { detail: 'No start fits', code: 'invalid_plan' } },
    });
    const failed = await runJob('/run/job', {}, '/run/jobs', (body) => body).catch(
      (cause: unknown) => cause,
    );
    expect(failed).toBeInstanceOf(ApiError);
    expect((failed as ApiError).message).toBe('No start fits');
  });

  it('stops the run on the server when aborted', async () => {
    const deleted: string[] = [];
    stubApi({
      '/api/run/job': { body: job('running', 0) },
      '/api/planner/jobs/j1': (url, init) => {
        if (init?.method === 'DELETE') deleted.push(url.pathname);
        return jsonResponse(job('running', 5));
      },
    });
    const controller = new AbortController();
    const running = runJob('/run/job', {}, '/run/jobs', (body) => body, {
      signal: controller.signal,
    });
    controller.abort();
    const stopped = await running.catch((cause: unknown) => cause);
    expect(isStopped(stopped)).toBe(true);
    expect(deleted).toEqual(['/api/planner/jobs/j1']);
  });

  it('stops a run aborted before its start answered, and keeps no result of an aborted one', async () => {
    const deleted: string[] = [];
    stubApi({
      '/api/run/job': { body: job('running', 0) },
      '/api/planner/jobs/j1': (url, init) => {
        if (init?.method === 'DELETE') deleted.push(url.pathname);
        return jsonResponse(job('running', 5));
      },
    });
    const early = new AbortController();
    const running = runJob('/run/job', {}, '/run/jobs', (body) => body, { signal: early.signal });
    early.abort();
    expect(isStopped(await running.catch((cause: unknown) => cause))).toBe(true);
    expect(deleted).toEqual(['/api/planner/jobs/j1']);

    // Aborted while the last status was on its way: the run ended, its result is not read.
    const late = new AbortController();
    stubApi({
      '/api/run/job': { body: job('running', 0) },
      '/api/planner/jobs/j1': () => {
        late.abort();
        return jsonResponse(job('done', 100));
      },
      '/api/run/jobs/j1': { body: { answer: 42 } },
    });
    const ended = runJob('/run/job', {}, '/run/jobs', (body) => body, { signal: late.signal });
    expect(isStopped(await ended.catch((cause: unknown) => cause))).toBe(true);
  });
});
