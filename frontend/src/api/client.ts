/**
 * Minimal JSON client for the ChartLab API. Errors follow RFC 9457 problem+json.
 * Response types come from the backend OpenAPI schema: `src/api/schema.ts` is generated
 * (`scripts/gen-api.ps1`), never edited by hand, and the `check:api` gate fails when it is stale.
 */

import type { components } from './schema.ts';
import { datesIn } from '../components/calendar.ts';

/** Response and model schemas of the API, exactly as the backend declares them. */
export type Schemas = components['schemas'];

export interface Problem {
  title: string;
  status: number;
  detail: string;
  code: string;
  /** The input the error is about, and the one date that clears it (the planner, ADR 0081). */
  field?: string | undefined;
  fix?: string | undefined;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly field: string | undefined;
  readonly fix: string | undefined;
  private readonly said: string;

  /** Its dates and amounts as the settings say when it is read (ADR 0079, QW5). */
  override get message(): string {
    return datesIn(this.said);
  }

  constructor(problem: Problem) {
    super();
    this.said = problem.detail || problem.title;
    this.name = 'ApiError';
    this.status = problem.status;
    this.code = problem.code;
    this.field = problem.field;
    this.fix = problem.fix;
  }
}

/** The backend does not answer at all (closed, or not started yet), so no `ApiError` of its own.
 *  Queries wait for it (main.tsx) and `ServerDown` says so over every view (QW2). */
export class ServerDownError extends Error {
  constructor() {
    super("ChartLab's server does not answer.");
    this.name = 'ServerDownError';
  }
}

/** `fetch` of `/api${path}`; the browser's "Failed to fetch" becomes a `ServerDownError`. */
export async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch (e) {
    throw e instanceof TypeError ? new ServerDownError() : e; // an abort stays an abort
  }
  // The phone's private network answers for a computer whose ChartLab is closed (PH4); ChartLab's own
  // 502 says why, in JSON.
  if (response.status === 502 && !response.headers.get('content-type')?.includes('json'))
    throw new ServerDownError();
  // Only the phone's door answers 401 (PH1): it was disconnected, and its first page asks for a code.
  if (response.status === 401) window.location.reload();
  return response;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

/** `body` as a record that has `field`, or an "Unexpected <what>" error. */
export function checked(body: unknown, field: string, what: string): Record<string, unknown> {
  if (!isRecord(body) || !(field in body)) throw new Error(`Unexpected ${what}`);
  return body;
}

/** The backend's own words for why a body is refused (a validator's), not "validation failed". */
function reason(body: Record<string, unknown>): string | undefined {
  const errors: unknown = body['errors'];
  const first: unknown = Array.isArray(errors) ? errors[0] : undefined;
  const said = isRecord(first) && typeof first['msg'] === 'string' ? first['msg'] : '';
  return said.startsWith(OURS) ? said.slice(OURS.length) : undefined;
}
const OURS = 'Value error, ';

function toProblem(status: number, statusText: string, body: unknown): Problem {
  if (isRecord(body) && typeof body['detail'] === 'string') {
    return {
      title: typeof body['title'] === 'string' ? body['title'] : statusText,
      status,
      detail: reason(body) ?? body['detail'],
      code: typeof body['code'] === 'string' ? body['code'] : 'unknown',
      field: typeof body['field'] === 'string' ? body['field'] : undefined,
      fix:
        typeof body['fix'] === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(body['fix'])
          ? body['fix']
          : undefined,
    };
  }
  return { title: statusText, status, detail: statusText, code: 'unknown' };
}

/**
 * GET `/api${path}` and validate the body with `parse`.
 * `parse` receives `unknown` so every response is checked at runtime, never blindly cast.
 */
export async function apiGet<T>(
  path: string,
  parse: (body: unknown) => T,
  init?: RequestInit,
): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set('Accept', 'application/json');
  const response = await request(path, { ...init, headers });
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(toProblem(response.status, response.statusText, body));
  }
  return parse(body);
}

/** POST `body` as JSON to `/api${path}` and validate the response with `parse`. */
export async function apiPost<T>(
  path: string,
  body: unknown,
  parse: (body: unknown) => T,
  init?: RequestInit,
): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set('Content-Type', 'application/json');
  return apiGet(path, parse, { ...init, method: 'POST', headers, body: JSON.stringify(body) });
}

/** PUT `body` as JSON to `/api${path}` and validate the response with `parse`. */
export async function apiPut<T>(
  path: string,
  body: unknown,
  parse: (body: unknown) => T,
  init: RequestInit = {},
): Promise<T> {
  return apiGet(path, parse, {
    ...init,
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

/** PATCH `body` as JSON to `/api${path}` and validate the response with `parse`. */
export async function apiPatch<T>(
  path: string,
  body: unknown,
  parse: (body: unknown) => T,
): Promise<T> {
  return apiGet(path, parse, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

/**
 * Field reader that only accepts keys of the schema type `T`, so a renamed or removed API field
 * breaks the build instead of silently reading `undefined`. Values stay `unknown` and are checked.
 */
// eslint-disable-next-line @typescript-eslint/no-unnecessary-type-parameters -- T only narrows the keys
export function fieldsOf<T>(record: Record<string, unknown>): (key: keyof T & string) => unknown {
  return (key) => record[key];
}

export { isRecord };

/** The message to show for a failed request (an `ApiError` carries the problem's detail). */
export const errorText = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** DELETE `path` (on top of `revision`, for a document); a missing one counts as deleted. */
export async function apiDelete(path: string, revision?: number): Promise<void> {
  const query = revision === undefined ? '' : `?revision=${String(revision)}`;
  const response = await request(`${path}${query}`, { method: 'DELETE' });
  if (!response.ok && response.status !== 404) {
    const body: unknown = await response.json().catch(() => null);
    throw new ApiError(toProblem(response.status, response.statusText, body));
  }
}
