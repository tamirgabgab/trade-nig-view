import { useQuery, type QueryClient } from '@tanstack/react-query';

import {
  ApiError,
  apiDelete,
  apiGet,
  apiPatch,
  apiPost,
  apiPut,
  isRecord,
  request,
  type Problem,
  type Schemas,
} from './client.ts';
import { list } from './strategies.ts';

/**
 * The chat beside every view (XY8 and XY9, ADR 0180). An answer streams from
 * `POST /api/assistant/chat` as server-sent events, read here with `fetch` (an `EventSource` only
 * GETs); Stop asks the backend to cancel it, which closes its request to Anthropic. The key never
 * reaches the page.
 */

export type ChatMessage = Schemas['ChatMessage'];
export type ChatPart = Schemas['ChatPart'];
export type ConversationRow = Schemas['ConversationRow'];
export type Conversation = Schemas['Conversation'];
export type ChatRequest = Schemas['ChatRequest'];
export type ScreenContext = Schemas['ScreenContext'];
export type ChatEvents = Schemas['ChatEvents'];

/** One event of the stream: its name and its data, as `ChatEvents` declares them. */
export type ChatEvent = {
  [K in keyof ChatEvents]: { name: K; data: ChatEvents[K] };
}[keyof ChatEvents];

export type ChatProposal = Schemas['ChatProposal'];
export type ProposalState = Schemas['ProposalState']['state'];

/** Every event's name, once: a name the backend adds and this misses fails the typecheck. */
const EVENT_NAMES: Record<keyof ChatEvents, true> = {
  start: true,
  text: true,
  tool_call: true,
  tool_result: true,
  proposal: true,
  cost: true,
  error: true,
  done: true,
};
const NAMES = new Set<string>(Object.keys(EVENT_NAMES));

/**
 * The whole events in `buffer` (each ends with a blank line) and what is left of it. The backend
 * writes one `event:` and one `data:` line per event; anything else is skipped.
 */
export function parseEvents(buffer: string): { events: ChatEvent[]; rest: string } {
  const blocks = buffer.replace(/\r\n/g, '\n').split('\n\n');
  const rest = blocks.pop() ?? '';
  const events: ChatEvent[] = [];
  for (const block of blocks) {
    let name = '';
    let data = '';
    for (const line of block.split('\n')) {
      if (line.startsWith('event: ')) name = line.slice(7);
      else if (line.startsWith('data: ')) data += line.slice(6);
    }
    if (!NAMES.has(name) || data === '') continue;
    try {
      // The backend's own events (ChatEvents); the panel reads them by name.
      events.push({ name, data: JSON.parse(data) as never } as ChatEvent);
    } catch {
      // A broken line is skipped; the `done` event carries the whole answer anyway.
    }
  }
  return { events, rest };
}

/** Ask one question; `onEvent` gets each event as it arrives. A refusal before the stream
 *  (no key, the budget, a busy conversation) throws an `ApiError`. */
export async function streamChat(
  body: ChatRequest,
  onEvent: (event: ChatEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const init: RequestInit = {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify(body),
  };
  if (signal !== undefined) init.signal = signal;
  const response = await request('/assistant/chat', init);
  if (!response.ok || response.body === null) {
    const problem: unknown = await response.json().catch(() => null);
    const p = isRecord(problem) ? problem : {};
    throw new ApiError({
      title: typeof p['title'] === 'string' ? p['title'] : response.statusText,
      status: response.status,
      detail: typeof p['detail'] === 'string' ? p['detail'] : response.statusText,
      code: typeof p['code'] === 'string' ? p['code'] : 'unknown',
    } satisfies Problem);
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const parsed = parseEvents(buffer + value);
    buffer = parsed.rest;
    parsed.events.forEach(onEvent);
  }
}

export const stopChat = (id: number) =>
  apiPost(`/assistant/chat/${String(id)}/stop`, {}, () => undefined);

export const CONVERSATIONS_KEY = ['chat-conversations'] as const;

// The backend built these from its own models; their shape is checked there.
const rows = (body: unknown) => list(body) as ConversationRow[];
const conversation = (body: unknown) => {
  if (!isRecord(body) || !Array.isArray(body['messages'])) throw new Error('Unexpected chat');
  return body as unknown as Conversation;
};

export const useConversations = () =>
  useQuery({
    queryKey: CONVERSATIONS_KEY,
    queryFn: () => apiGet('/assistant/conversations', rows),
  });

export const fetchConversation = (client: QueryClient, id: number) =>
  client.query({
    queryKey: ['chat-conversation', id],
    staleTime: 0,
    retry: false, // the drawer says why, at once
    queryFn: () => apiGet(`/assistant/conversations/${String(id)}`, conversation),
  });

export const renameConversation = (id: number, title: string) =>
  apiPatch(`/assistant/conversations/${String(id)}`, { title }, () => undefined);

export const deleteConversation = (id: number) =>
  apiDelete(`/assistant/conversations/${String(id)}`);

export const restoreConversation = (id: number) =>
  apiPost(`/assistant/conversations/${String(id)}/restore`, {}, () => undefined);

/** What the user did with a proposal's card (XY10): kept with the conversation. */
export const setProposalState = (conversation: number, id: string, state: ProposalState) =>
  apiPut(
    `/assistant/conversations/${String(conversation)}/proposals/${encodeURIComponent(id)}`,
    { state },
    () => undefined,
  );
