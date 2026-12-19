import type { QueryClient } from '@tanstack/react-query';
import { create } from 'zustand';

import {
  CONVERSATIONS_KEY,
  fetchConversation,
  setProposalState,
  stopChat,
  streamChat,
  type ChatEvent,
  type ChatMessage,
  type ChatPart,
  type ProposalState,
} from '../api/chat.ts';
import { ApiError, errorText } from '../api/client.ts';
import { useChatStore } from '../store/chatStore.ts';
import { screenContext } from './screenContext.ts';

/**
 * The conversation shown in the chat panel and the answer streaming into it (XY8, ADR 0180). It
 * lives outside the panel, so closing the panel neither stops an answer nor loses it.
 */
interface LiveChat {
  /** The open conversation's messages, the streaming answer last. */
  messages: ChatMessage[];
  streaming: boolean;
  /** A refusal before the answer began (the key, the budget, a busy conversation). */
  error: string | null;
  /** The id of the conversation `messages` belong to (null: a new one). */
  loaded: number | null;
}

export const useLiveChat = create<LiveChat>()(() => ({
  messages: [],
  streaming: false,
  error: null,
  loaded: null,
}));

const set = useLiveChat.setState;
let controller: AbortController | null = null;
/** The conversation answering now (from its `start` event): Stop stops this one. */
let answering: number | null = null;

const now = () => Math.floor(Date.now() / 1000);

/** The streaming answer (the last message) with `change` applied. */
function patchAnswer(change: (answer: ChatMessage) => ChatMessage): void {
  set((s) => {
    const last = s.messages.at(-1);
    if (last?.role !== 'assistant') return s;
    return { messages: [...s.messages.slice(0, -1), change(last)] };
  });
}

function withText(answer: ChatMessage, text: string): ChatMessage {
  const parts = answer.parts ?? [];
  const last = parts.at(-1);
  return last?.kind === 'text'
    ? { ...answer, parts: [...parts.slice(0, -1), { ...last, text: (last.text ?? '') + text }] }
    : { ...answer, parts: [...parts, { kind: 'text', text }] };
}

/** A conversation being opened (`show`): no question goes until its messages are here. */
function loading(): boolean {
  const id = useChatStore.getState().conversationId;
  return id !== null && id !== useLiveChat.getState().loaded;
}

/** One event applied to the panel's state. */
export function apply(event: ChatEvent, client: QueryClient): void {
  switch (event.name) {
    case 'start':
      answering = event.data.conversation_id;
      useChatStore.getState().open(event.data.conversation_id);
      set({ loaded: event.data.conversation_id });
      void client.invalidateQueries({ queryKey: CONVERSATIONS_KEY });
      return;
    case 'text':
      patchAnswer((a) => withText(a, event.data.text));
      return;
    case 'tool_call': {
      const part: ChatPart = { kind: 'tool', ...event.data, ok: null, result: null };
      patchAnswer((a) => ({ ...a, parts: [...(a.parts ?? []), part] }));
      return;
    }
    case 'tool_result':
      patchAnswer((a) => ({
        ...a,
        parts: (a.parts ?? []).map((p) =>
          p.kind === 'tool' && p.id === event.data.id
            ? { ...p, ok: event.data.ok, result: event.data.result }
            : p,
        ),
      }));
      return;
    case 'proposal': {
      const part: ChatPart = { kind: 'proposal', proposal: event.data };
      patchAnswer((a) => ({ ...a, parts: [...(a.parts ?? []), part] }));
      return;
    }
    case 'cost':
      patchAnswer((a) => ({ ...a, usage: event.data.usage }));
      return;
    case 'error':
      patchAnswer((a) => ({ ...a, error: event.data.detail }));
      return;
    case 'done':
      patchAnswer(() => event.data.message);
      return;
  }
}

interface CardState {
  conversation: number;
  id: string;
  state: ProposalState;
}
/** The newest state of each card ('conversation/id'), and those not kept (409 while their
 *  conversation answered, a network or server failure), sent again once the next answer is done. */
const newest = new Map<string, CardState>();
const pending = new Map<string, CardState>();

async function keep(card: CardState): Promise<void> {
  const key = `${String(card.conversation)}/${card.id}`;
  newest.set(key, card);
  pending.delete(key);
  try {
    await setProposalState(card.conversation, card.id, card.state);
  } catch (e) {
    if (newest.get(key) !== card) return; // a newer state was asked for since
    const status = e instanceof ApiError ? e.status : 0;
    if (status === 409 || status === 0 || status >= 500) pending.set(key, card);
    // Else a reload would show the card as before (Apply again): say so.
    if (status !== 409)
      set({ error: `The card's ${card.state} state was not kept (${errorText(e)})` });
  }
}

/** A proposal's card applied, dismissed or undone (XY10): shown at once, kept with its
 *  conversation (after the answer streaming in it, if one is). */
export function markCard(conversation: number, id: string, state: ProposalState): void {
  if (useLiveChat.getState().loaded === conversation) {
    set((s) => ({
      messages: s.messages.map((m) =>
        m.parts?.some((p) => p.proposal?.id === id) === true
          ? {
              ...m,
              parts: m.parts.map((p) =>
                p.proposal?.id === id ? { ...p, proposal: { ...p.proposal, state } } : p,
              ),
            }
          : m,
      ),
    }));
  }
  void keep({ conversation, id, state });
}

/** Ask `text` in the open conversation (or a new one). */
export async function ask(text: string, client: QueryClient): Promise<void> {
  const { conversationId, screen } = useChatStore.getState();
  if (loading()) return;
  const screenOn = screen;
  set((s) => ({
    error: null,
    streaming: true,
    messages: [
      ...s.messages,
      { role: 'user', at: now(), text, screen: screenOn, stopped: false },
      { role: 'assistant', at: now(), parts: [], screen: false, stopped: false },
    ],
  }));
  controller = new AbortController();
  try {
    await streamChat(
      { conversation_id: conversationId, text, screen: screenOn ? screenContext() : null },
      (event) => {
        apply(event, client);
      },
      controller.signal,
    );
  } catch (e) {
    if (e instanceof ApiError) {
      set((s) => ({ messages: s.messages.slice(0, -2), error: errorText(e) }));
    } else if (!(e instanceof DOMException && e.name === 'AbortError')) {
      patchAnswer((a) => ({ ...a, error: errorText(e) }));
    }
  } finally {
    controller = null;
    answering = null;
    set({ streaming: false });
    const again = [...pending.values()];
    pending.clear();
    for (const card of again) void keep(card);
    void client.invalidateQueries({ queryKey: CONVERSATIONS_KEY });
    void client.invalidateQueries({ queryKey: ['assistant', 'usage'], exact: true });
  }
}

/** Stop the answer: the backend cancels it (it is kept with what had arrived). */
export async function stop(): Promise<void> {
  if (answering !== null) {
    await stopChat(answering);
  } else {
    controller?.abort(); // before the stream began: nothing was sent to Claude yet
  }
}

/** Show conversation `id` (null: a new, empty one); not while an answer streams into the panel. */
export async function show(id: number | null, client: QueryClient): Promise<void> {
  const busy = () => useLiveChat.getState().streaming;
  if (busy()) return;
  useChatStore.getState().open(id);
  set({ messages: [], error: null, loaded: null }); // nothing of the last one while it loads
  if (id === null) return;
  try {
    const c = await fetchConversation(client, id);
    if (!busy()) set({ messages: c.messages, error: null, loaded: id }); // a question asked meanwhile
  } catch {
    if (busy()) return;
    useChatStore.getState().open(null); // deleted meanwhile
    set({ messages: [], error: null, loaded: null });
  }
}
