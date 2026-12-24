import { QueryClient } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { parseEvents } from '../api/chat.ts';
import { setAmountsHidden } from '../components/formatNumber.ts';
import { togglesChat } from '../components/keyTarget.ts';
import { useChatStore } from '../store/chatStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { ChatDrawer } from './ChatDrawer.tsx';
import { ChatMarkdown } from './ChatMarkdown.tsx';
import { ChatPanel } from './ChatPanel.tsx';
import { show, useLiveChat } from './liveChat.ts';
import { toolLabel } from './toolLabel.ts';

const INFO = { enabled: true, models: [] };
const MONTH = {
  month: '2026-12',
  time_zone: 'UTC',
  calls: 2,
  cost_usd: 0.05,
  at_least: false,
  budget_usd: null,
  blocked: false,
  by_task: [],
  by_model: [],
};
const USAGE = {
  model: 'claude-opus-5-5',
  calls: 2,
  input_tokens: 1234,
  output_tokens: 567,
  cache_read_tokens: 8900,
  cache_write_tokens: 0,
  cost_usd: 0.0412,
  task: 'chat',
  effort: 'medium',
  max_tokens: 16000,
};
const TEXT =
  'AAPL’s RSI(14) is 55. See [the watchlist](learn:guide-chart#the-watchlist) and [out](https://example.com/?q=notes).';

const sse = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;

const EVENTS = [
  sse('start', { conversation_id: 7, title: 'What is AAPL’s RSI?' }),
  sse('cost', { usage: { ...USAGE, calls: 1 } }),
  sse('tool_call', { id: 't1', name: 'indicator', input: { symbol: 'AAPL', id: 'rsi' } }),
  sse('tool_result', { id: 't1', ok: true, result: '{"outputs":{"rsi":[55.0]}}' }),
  sse('text', { text: 'AAPL’s RSI(14) is 55. ' }),
  sse('text', { text: TEXT.slice('AAPL’s RSI(14) is 55. '.length) }),
  sse('cost', { usage: USAGE }),
  sse('done', {
    message: {
      role: 'assistant',
      at: 1,
      text: null,
      screen: false,
      parts: [
        {
          kind: 'tool',
          id: 't1',
          name: 'indicator',
          input: { symbol: 'AAPL', id: 'rsi' },
          ok: true,
          result: '{"outputs":{"rsi":[55.0]}}',
        },
        {
          kind: 'text',
          text: 'AAPL’s RSI(14) is 55. See [the watchlist](learn:guide-chart#the-watchlist) and out.',
        },
      ],
      usage: USAGE,
      stopped: false,
      error: null,
    },
  }),
];

/** A streamed response that sends `chunks`, then stays open until the request is aborted. */
function stream(chunks: string[], hold = false, signal?: AbortSignal | null): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const c of chunks) controller.enqueue(encoder.encode(c));
      if (!hold) controller.close();
      signal?.addEventListener('abort', () => {
        controller.error(new DOMException('aborted', 'AbortError'));
      });
    },
  });
  return new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
}

const KEPT = (id: number, title: string, text: string) =>
  jsonResponse({
    id,
    title,
    created: 1,
    updated: 2,
    messages: [{ role: 'user', at: 1, text, screen: false, parts: [], stopped: false }],
  });

beforeEach(() => {
  useLiveChat.setState({ messages: [], streaming: false, error: null, loaded: null });
  useChatStore.setState({ conversationId: null, screen: true });
  useUiStore.setState({ view: 'chart', chatOver: false });
});

describe('parseEvents', () => {
  it('reads whole events and keeps the rest for the next chunk', () => {
    const { events, rest } = parseEvents(
      `${sse('text', { text: 'a' })}${sse('nope', {})}event: text\ndata: {"te`,
    );
    expect(events).toEqual([{ name: 'text', data: { text: 'a' } }]);
    expect(rest).toBe('event: text\ndata: {"te');
  });
});

describe('toolLabel', () => {
  it('names the call as a row reads it', () => {
    expect(toolLabel('bars', { symbol: 'AAPL', interval: '1D' })).toBe('read: AAPL 1D bars');
    expect(toolLabel('quotes', { symbols: ['AAPL', 'MSFT'] })).toBe('read: quotes of AAPL, MSFT');
    expect(toolLabel('learn_page', { slug: 'rsi' })).toBe('read: rsi guide page');
  });
});

describe('Ctrl+/', () => {
  it('is the physical slash key with Ctrl, on any layout, and never a bare /', () => {
    const key = (init: KeyboardEventInit) => new KeyboardEvent('keydown', init);
    expect(togglesChat(key({ code: 'Slash', key: '.', ctrlKey: true }))).toBe(true); // Hebrew
    expect(togglesChat(key({ code: 'Slash', key: '/', metaKey: true }))).toBe(true);
    expect(togglesChat(key({ code: 'Slash', key: '/' }))).toBe(false);
    expect(togglesChat(key({ code: 'Slash', key: '/', ctrlKey: true, shiftKey: true }))).toBe(
      false,
    );
  });
});

describe('ChatMarkdown', () => {
  it('opens only learn links and loads no picture', () => {
    render(
      <ChatMarkdown text="[a](learn:rsi#how-it-works) [b](https://example.com) ![c](https://e.x/i.png) <img src=x>" />,
    );
    expect(screen.getByRole('link', { name: 'a' })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'b' })).toBeNull();
    expect(screen.getByText('b')).toBeInTheDocument();
    expect(document.querySelector('img')).toBeNull();
  });
});

describe('ChatPanel', () => {
  it('streams an answer with its tool row, its links and its cost', async () => {
    const sent: unknown[] = [];
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/usage': { body: MONTH },
      '/api/assistant/conversations': { body: [] },
      '/api/assistant/chat': (_url, init) => {
        sent.push(JSON.parse(init?.body as string));
        return Promise.resolve(stream(EVENTS));
      },
    });
    renderWithQuery(<ChatPanel />);
    const box = await screen.findByRole('textbox', { name: 'Ask Claude' });
    await waitFor(() => {
      expect(box).toBeEnabled();
    });
    await userEvent.type(box, 'What is AAPL’s RSI?{Enter}');
    expect(await screen.findByText('read: AAPL rsi indicator')).toBeInTheDocument();
    expect(await screen.findByText(/AAPL’s RSI\(14\) is 55/)).toBeInTheDocument();
    expect(
      screen.getByText(/about \$0\.04 · 2 rounds · 1,234 in · 567 out · 8,900 from cache/),
    ).toBeInTheDocument();
    expect(sent).toEqual([
      expect.objectContaining({
        conversation_id: null,
        text: 'What is AAPL’s RSI?',
        screen: expect.objectContaining({ view: 'chart' }) as unknown,
      }),
    ]);
    expect(useChatStore.getState().conversationId).toBe(7);
    expect(screen.queryByRole('link', { name: 'out' })).toBeNull();
    await userEvent.click(screen.getByRole('link', { name: 'the watchlist' }));
    expect(useUiStore.getState().learnFor).toBe('page:guide-chart#the-watchlist');
    await userEvent.click(screen.getByText('read: AAPL rsi indicator'));
    expect(screen.getByText(/"rsi": \[/)).toBeInTheDocument();
  });

  it('without "This screen" sends no screen', async () => {
    const sent: { screen: unknown }[] = [];
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/usage': { body: MONTH },
      '/api/assistant/conversations': { body: [] },
      '/api/assistant/chat': (_url, init) => {
        sent.push(JSON.parse(init?.body as string) as { screen: unknown });
        return Promise.resolve(stream(EVENTS));
      },
    });
    renderWithQuery(<ChatPanel />);
    await userEvent.click(await screen.findByRole('checkbox', { name: 'This screen' }));
    const box = screen.getByRole('textbox', { name: 'Ask Claude' });
    await waitFor(() => {
      expect(box).toBeEnabled();
    });
    await userEvent.type(box, 'Hi{Enter}');
    await waitFor(() => {
      expect(sent).toHaveLength(1);
    });
    expect(sent[0]?.screen).toBeNull();
    expect(useChatStore.getState().screen).toBe(false);
  });

  it('Stop asks the backend to stop the answer', async () => {
    const stopped = vi.fn(() => jsonResponse({ stopped: true }));
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/usage': { body: MONTH },
      '/api/assistant/conversations': { body: [] },
      '/api/assistant/chat': (_url, init) =>
        Promise.resolve(
          stream(
            [sse('start', { conversation_id: 9, title: 'Long' }), sse('text', { text: 'Half' })],
            true,
            init?.signal,
          ),
        ),
      '/api/assistant/chat/9/stop': stopped,
    });
    renderWithQuery(<ChatPanel />);
    const box = await screen.findByRole('textbox', { name: 'Ask Claude' });
    await waitFor(() => {
      expect(box).toBeEnabled();
    });
    await userEvent.type(box, 'Long?{Enter}');
    expect(await screen.findByText('Half')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Stop' }));
    expect(stopped).toHaveBeenCalledTimes(1);
  });

  it('a refusal before the answer shows why and keeps nothing', async () => {
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/usage': { body: MONTH },
      '/api/assistant/conversations': { body: [] },
      '/api/assistant/chat': {
        status: 402,
        body: {
          title: 'Payment Required',
          detail: 'This month’s Claude budget is spent',
          code: 'claude_budget',
        },
      },
    });
    renderWithQuery(<ChatPanel />);
    const box = await screen.findByRole('textbox', { name: 'Ask Claude' });
    await waitFor(() => {
      expect(box).toBeEnabled();
    });
    await userEvent.type(box, 'More{Enter}');
    expect(await screen.findByRole('alert')).toHaveTextContent('budget is spent');
    expect(useLiveChat.getState().messages).toEqual([]);
  });

  it('without a key says Claude is off and sends nothing', async () => {
    const chat = vi.fn(() => jsonResponse({}));
    stubApi({
      '/api/assistant': { body: { enabled: false, models: [] } },
      '/api/assistant/conversations': { body: [] },
      '/api/assistant/chat': chat,
    });
    renderWithQuery(<ChatPanel />);
    expect(await screen.findByText(/Claude is off/)).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Ask Claude' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
    expect(chat).not.toHaveBeenCalled();
  });

  it('opens a kept conversation and deletes one with Undo', async () => {
    const restored = vi.fn(() => jsonResponse({}));
    const deleted = vi.fn(() => Promise.resolve(new Response(null, { status: 204 })));
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/usage': { body: MONTH },
      '/api/assistant/conversations': {
        body: [{ id: 3, title: 'שאלה על RSI', created: 1, updated: 2 }],
      },
      '/api/assistant/conversations/3': (_url, init) =>
        init?.method === 'DELETE'
          ? deleted()
          : jsonResponse({
              id: 3,
              title: 'שאלה על RSI',
              created: 1,
              updated: 2,
              messages: [
                {
                  role: 'user',
                  at: 1,
                  text: 'מה ה-RSI?',
                  screen: false,
                  parts: [],
                  stopped: false,
                },
              ],
            }),
      '/api/assistant/conversations/3/restore': restored,
    });
    renderWithQuery(<ChatPanel />);
    await userEvent.click(await screen.findByRole('button', { name: 'Conversations' }));
    await userEvent.click(await screen.findByRole('button', { name: 'שאלה על RSI' }));
    expect(await screen.findByText('מה ה-RSI?')).toHaveAttribute('dir', 'auto');
    await userEvent.click(screen.getByRole('button', { name: 'Conversations' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Delete שאלה על RSI' }));
    await waitFor(() => {
      expect(deleted).toHaveBeenCalledTimes(1);
    });
    const toast = useUiStore.getState().toast;
    expect(toast?.message).toBe('Deleted “שאלה על RSI”');
    act(() => {
      toast?.action?.run();
    });
    await waitFor(() => {
      expect(restored).toHaveBeenCalledTimes(1);
    });
  });

  it('a conversation’s title hides its amounts with Hide amounts on (QW5)', async () => {
    setAmountsHidden(true);
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/usage': { body: MONTH },
      '/api/assistant/conversations': {
        body: [{ id: 3, title: 'Sell 40 shares for $9,000?', created: 1, updated: 2 }],
      },
    });
    renderWithQuery(<ChatPanel />);
    await userEvent.click(await screen.findByRole('button', { name: 'Conversations' }));
    const hidden = 'Sell •••• shares for ••••?';
    expect(await screen.findByRole('button', { name: hidden })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: `Delete ${hidden}` })).toBeInTheDocument();
    setAmountsHidden(false);
  });

  it('while an answer streams, another conversation cannot open and Stop stops the answering one', async () => {
    const stopped = vi.fn(() => jsonResponse({ stopped: true }));
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/usage': { body: MONTH },
      '/api/assistant/conversations': { body: [{ id: 3, title: 'Older', created: 1, updated: 2 }] },
      '/api/assistant/conversations/3': () => KEPT(3, 'Older', 'An older question'),
      '/api/assistant/chat': (_url, init) =>
        Promise.resolve(
          stream(
            [sse('start', { conversation_id: 9, title: 'Long' }), sse('text', { text: 'Half' })],
            true,
            init?.signal,
          ),
        ),
      '/api/assistant/chat/9/stop': stopped,
    });
    renderWithQuery(<ChatPanel />);
    const box = await screen.findByRole('textbox', { name: 'Ask Claude' });
    await waitFor(() => {
      expect(box).toBeEnabled();
    });
    await userEvent.type(box, 'Long?{Enter}');
    expect(await screen.findByText('Half')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Conversations' }));
    const older = await screen.findByRole('button', { name: 'Older' });
    expect(older).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Delete Older' })).toBeDisabled();
    await act(async () => {
      await show(3, new QueryClient()); // and the store refuses it too
    });
    expect(screen.queryByText('An older question')).not.toBeInTheDocument();
    expect(useChatStore.getState().conversationId).toBe(9);
    await userEvent.click(screen.getByRole('button', { name: 'Stop' }));
    expect(stopped).toHaveBeenCalledTimes(1);
  });

  it('Escape leaves the title as it was, and Enter renames once', async () => {
    const renamed = vi.fn(() => jsonResponse({}));
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/usage': { body: MONTH },
      '/api/assistant/conversations': { body: [{ id: 3, title: 'Older', created: 1, updated: 2 }] },
      '/api/assistant/conversations/3': (_url, init) =>
        init?.method === 'PATCH' ? renamed() : KEPT(3, 'Older', 'An older question'),
    });
    renderWithQuery(<ChatPanel />);
    await userEvent.click(await screen.findByRole('button', { name: 'Conversations' }));
    // Chrome fires blur on the input as the key removes it (jsdom does not): both in one act.
    const press = async (key: string) => {
      await userEvent.click(await screen.findByRole('button', { name: 'Rename Older' }));
      const input = screen.getByRole('textbox', { name: 'New title of Older' });
      await userEvent.type(input, 'x');
      act(() => {
        fireEvent.keyDown(input, { key });
        fireEvent.blur(input);
      });
    };
    await press('Escape');
    expect(renamed).not.toHaveBeenCalled();
    await press('Enter');
    await waitFor(() => {
      expect(renamed).toHaveBeenCalledTimes(1);
    });
  });
});

describe('toggleChat', () => {
  it('is the side panel’s tab on the chart and a drawer over a page', () => {
    useUiStore.setState({ view: 'chart', chatOver: false, sidebarTab: 'watchlist' });
    useUiStore.getState().toggleChat(false);
    expect(useUiStore.getState().sidebarTab).toBe('chat');
    expect(useUiStore.getState().chatOver).toBe(false);
    useUiStore.setState({ view: 'planner' });
    useUiStore.getState().toggleChat(false);
    expect(useUiStore.getState().chatOver).toBe(true);
    useUiStore.getState().toggleChat(false);
    expect(useUiStore.getState().chatOver).toBe(false);
  });
});

describe('a conversation loading and the drawer', () => {
  it('a conversation being opened shows nothing of the last one and takes no question yet', async () => {
    const chat = vi.fn(() => jsonResponse({}));
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/usage': { body: MONTH },
      '/api/assistant/conversations': { body: [] },
      '/api/assistant/conversations/3': () => new Promise<Response>(() => undefined), // still loading
      '/api/assistant/chat': chat,
    });
    useLiveChat.setState({
      loaded: 1,
      messages: [
        { role: 'user', at: 1, text: 'From conversation one', screen: false, stopped: false },
      ],
    });
    useChatStore.setState({ conversationId: 1 });
    renderWithQuery(<ChatPanel />);
    const box = await screen.findByRole('textbox', { name: 'Ask Claude' });
    await waitFor(() => {
      expect(box).toBeEnabled();
    });
    act(() => {
      void show(3, new QueryClient());
    });
    expect(screen.queryByText('From conversation one')).not.toBeInTheDocument();
    await userEvent.type(box, 'Too early{Enter}');
    expect(chat).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
  });

  it('Esc closes the drawer first and a panel under it keeps its Esc', () => {
    const under = vi.fn((e: KeyboardEvent) => e.defaultPrevented);
    const listener = (e: KeyboardEvent) => under(e);
    window.addEventListener('keydown', listener); // a page's panel, registered before the drawer
    stubApi({ '/api/assistant': { body: INFO }, '/api/assistant/conversations': { body: [] } });
    useUiStore.setState({ view: 'planner', chatOver: true });
    renderWithQuery(<ChatDrawer />);
    fireEvent.keyDown(document.body, { key: 'Escape' });
    window.removeEventListener('keydown', listener);
    expect(useUiStore.getState().chatOver).toBe(false);
    expect(under).toHaveReturnedWith(true); // it saw the Esc taken
  });
});
