import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';

import type { ChatMessage, ChatProposal } from '../api/chat.ts';
import { AGENT_LOG_KEY } from '../api/researchAgent.ts';
import { setAmountsHidden } from '../components/formatNumber.ts';
import { useHistoryStore } from '../store/historyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, stubApi } from '../test/render.tsx';
import { ChatMessageView } from './ChatMessageView.tsx';
import { useLiveChat } from './liveChat.ts';

// XY11 (ADR 0185): an untested watcher, a paper agent's variant with its records, and a research
// run's card: progress and Stop, its survivors applied through NT7's Approve, each one undo step.

const CONVERSATION = 9;
const calls: { method: string; path: string; body?: unknown }[] = [];

const card = (over: Partial<ChatProposal> & Pick<ChatProposal, 'kind'>): ChatProposal => ({
  id: `toolu_${over.kind}`,
  state: 'proposed',
  reason: 'Because.',
  symbol: null,
  basis: [],
  body: null,
  error: null,
  ...over,
});

const WATCHER_BODY = {
  symbol: 'AAPL',
  title: 'Untested: Up 2%',
  trigger: 'every',
  active: true,
  rule: { kind: 'watcher', filters: { groups: [] }, interval: '1D' },
};
const WATCHER = card({ kind: 'watcher', symbol: 'AAPL', body: WATCHER_BODY });

const part = (total: number, sharpe: number | null, deep: number, days: number) => ({
  days,
  total_return: total,
  sharpe,
  max_drawdown: deep,
});
const DEFINITION = {
  profile: 'position',
  strategies: [{ strategy: 'v2', symbols: ['AAPL'] }],
  start: '2026-01-02',
  mode: 'forward',
  weighting: 'equal',
};
const ORIGIN = { agent: 'acc1', proposal: 'toolu_agent', sharpe: 0.8 };
const AGENT = card({
  kind: 'agent',
  body: {
    agent_name: 'Position account',
    live: true,
    name: 'Position account · variant',
    definition: DEFINITION,
    origin: ORIGIN,
    compared: {
      current: { out_of_sample: part(0.12, 0.9, -0.08, 120), holdout: part(0.03, null, -0.02, 40) },
      proposed: {
        out_of_sample: part(0.18, 1.1, -0.06, 120),
        holdout: part(0.05, null, -0.01, 40),
      },
      holdout_from: '2026-06-01',
      days: [20500, 20501, 20502],
      current_curve: [1, 1.01, 1.02],
      proposed_curve: [1, 1.02, 1.03],
      exact: true,
      sharpe: 0.8,
      variants: 2,
      dsr: 0.41,
    },
  },
});

const RESEARCH = card({
  kind: 'research',
  body: { run: 'r1', job: 'j1', request: { set: { kind: 'symbols', symbols: ['AAPL'] } } },
});
const sample = { n: 30, mean_net: 0.004, mean_ci: { low: 0.001, high: 0.007 }, dates: 30 };
const SURVIVOR = {
  id: 'p1',
  run: 'r1',
  created: '',
  title: 'RSI 14 below 30',
  expression: 'rsi(14) < 30',
  filters: { groups: [] },
  set: { kind: 'symbols', symbols: ['AAPL'] },
  side: 'long',
  horizon: 10,
  holdout_from: 0,
  evidence: { holdout: sample, discovery: sample, q: 0.03, dsr: 0.97 },
  family: { candidates: 100, finalists: 20, tried: 300, holdout_family: 20, holdout_runs: 1 },
  luck: [],
  state: 'proposed',
};
let job = { id: 'j1', state: 'running', done_pct: 40, left_seconds: 10 };
let run: Record<string, unknown> = { id: 'r1', finished: null, error: null, proposals: [] };
let proposals: (typeof SURVIVOR)[] = [];
const plainLog = () => jsonResponse({ runs: [run], proposals });
let logRoute: () => Promise<Response> = plainLog;
const stubLog = (route: () => Promise<Response>) => {
  logRoute = route;
};

function show(...cards: ChatProposal[]) {
  return showWith(new QueryClient({ defaultOptions: { queries: { retry: false } } }), ...cards);
}

function showWith(client: QueryClient, ...cards: ChatProposal[]) {
  const message: ChatMessage = {
    role: 'assistant',
    at: 1,
    screen: false,
    stopped: false,
    parts: cards.map((proposal) => ({ kind: 'proposal', proposal })),
  };
  useLiveChat.setState({ messages: [message], loaded: CONVERSATION, streaming: false });
  const View = () => {
    const shown = useLiveChat((s) => s.messages[0]);
    return shown ? <ChatMessageView message={shown} live={false} /> : null;
  };
  return render(
    <QueryClientProvider client={client}>
      <View />
    </QueryClientProvider>,
  );
}

const stateOf = (id: string) =>
  useLiveChat.getState().messages[0]?.parts?.find((p) => p.proposal?.id === id)?.proposal?.state;
const toastUndo = () => {
  act(() => {
    useUiStore.getState().toast?.action?.run();
  });
};
const log = (method: string, path: string, init?: RequestInit) => {
  calls.push({
    method,
    path,
    ...(init?.body ? { body: JSON.parse(init.body as string) as unknown } : {}),
  });
};

beforeEach(() => {
  calls.length = 0;
  job = { id: 'j1', state: 'running', done_pct: 40, left_seconds: 10 };
  run = { id: 'r1', finished: null, error: null, proposals: [], family: null, studied: 0 };
  proposals = [];
  logRoute = plainLog;
  useHistoryStore.setState(useHistoryStore.getInitialState(), true);
  useUiStore.setState(useUiStore.getInitialState(), true);
  useLiveChat.setState(useLiveChat.getInitialState(), true);
  let made = 0;
  stubApi({
    [`/api/assistant/conversations/${String(CONVERSATION)}/proposals/toolu_watcher`]: () =>
      jsonResponse({}),
    [`/api/assistant/conversations/${String(CONVERSATION)}/proposals/toolu_agent`]: () =>
      jsonResponse({}),
    '/api/alerts': (_u, init) => {
      log(init?.method ?? 'GET', '/api/alerts', init);
      return jsonResponse({ ...WATCHER_BODY, id: 'w1', fired: 0 }, 201);
    },
    '/api/alerts/w1': (_u, init) => {
      log(init?.method ?? 'GET', '/api/alerts/w1');
      return Promise.resolve(new Response(null, { status: 204 }));
    },
    '/api/agents': (_u, init) => {
      made += 1;
      log(init?.method ?? 'GET', '/api/agents', init);
      return jsonResponse({ id: `v${String(made)}`, revision: 1, name: 'x', definition: {} });
    },
    ...Object.fromEntries(
      ['v1', 'v2'].flatMap((id) => [
        [
          `/api/agents/${id}/run`,
          (_u: URL, init?: RequestInit) => {
            log(init?.method ?? 'GET', `/api/agents/${id}/run`);
            return jsonResponse({ equity: [1], run: {} });
          },
        ],
        [
          `/api/agents/${id}`,
          (_u: URL, init?: RequestInit) => {
            log(init?.method ?? 'GET', `/api/agents/${id}`);
            return init?.method === 'DELETE'
              ? Promise.resolve(new Response(null, { status: 204 }))
              : jsonResponse({ id, revision: 2, name: 'x', definition: {} });
          },
        ],
      ]),
    ),
    '/api/planner/jobs/j1': (_u, init) => {
      log(init?.method ?? 'GET', '/api/planner/jobs/j1');
      if (init?.method === 'DELETE') job = { ...job, state: 'cancelled' };
      return init?.method === 'DELETE'
        ? Promise.resolve(new Response(null, { status: 204 }))
        : jsonResponse(job);
    },
    '/api/research/agent/log': () => {
      log('GET', '/api/research/agent/log');
      return logRoute();
    },
    '/api/research/agent/proposals/p1': (_u, init) => {
      log(init?.method ?? 'GET', '/api/research/agent/proposals/p1', init);
      const { state } = JSON.parse(init?.body as string) as { state: string };
      proposals = proposals.map((p) => ({ ...p, state }));
      return jsonResponse({ ...SURVIVOR, state });
    },
  });
});

describe('XY11 cards', () => {
  it('a research run’s reason hides its amounts with Hide amounts on (QW5)', async () => {
    setAmountsHidden(true);
    show({ ...RESEARCH, reason: 'You hold 120 shares worth $22,000.' });
    expect(await screen.findByText('You hold •••• shares worth ••••.')).toBeTruthy();
    setAmountsHidden(false);
  });

  it('marks a watcher Claude wrote as untested, and applies and undoes it as an alert', async () => {
    show(WATCHER);
    expect(await screen.findByText(/Untested: no research run tested/)).toBeTruthy();
    expect(screen.getByText('Add the watcher “Untested: Up 2%” on AAPL')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(stateOf(WATCHER.id)).toBe('applied');
    });
    expect(calls).toEqual([{ method: 'POST', path: '/api/alerts', body: WATCHER_BODY }]);
    toastUndo();
    await waitFor(() => {
      expect(calls.at(-1)).toEqual({ method: 'DELETE', path: '/api/alerts/w1' });
    });
    expect(stateOf(WATCHER.id)).toBe('proposed');
  });

  it('shows a variant’s walk-forward and holdout beside the agent, every number formatted', async () => {
    show(AGENT);
    const table = await screen.findByRole('table', { name: 'Walk-forward and holdout' });
    expect(table.textContent).toContain('+12.00%');
    expect(table.textContent).toContain('+18.00%');
    expect(table.textContent).toContain('−8.00%');
    expect(table.textContent).toContain('1.100'); // a Sharpe: a statistic
    expect(table.textContent).toContain('—'); // under 60 returns
    expect(screen.getByText(/Variant 2 proposed for this agent/).textContent).toContain('0.410');
    expect(screen.getByText(/The live account is not changed/)).toBeTruthy();
    expect(screen.getByRole('img', { name: /Cumulative return/ })).toBeTruthy();
  });

  it('applies a variant as a new paper agent with its origin, and Undo deletes it', async () => {
    show(AGENT);
    fireEvent.click(await screen.findByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(stateOf(AGENT.id)).toBe('applied');
    });
    expect(calls.slice(0, 2)).toEqual([
      {
        method: 'POST',
        path: '/api/agents',
        body: { name: 'Position account · variant', definition: DEFINITION, origin: ORIGIN },
      },
      { method: 'POST', path: '/api/agents/v1/run' },
    ]);
    expect(useHistoryStore.getState().past).toHaveLength(1);
    toastUndo();
    await waitFor(() => {
      expect(calls.at(-1)).toEqual({ method: 'DELETE', path: '/api/agents/v1' });
    });
    expect(stateOf(AGENT.id)).toBe('proposed');
    act(() => {
      useHistoryStore.getState().redo();
    });
    await waitFor(() => {
      expect(calls.at(-1)).toEqual({ method: 'POST', path: '/api/agents/v2/run' });
    });
    expect(stateOf(AGENT.id)).toBe('applied');
  });

  it('follows a research run’s progress and stops it', async () => {
    show(RESEARCH);
    expect(await screen.findByText('Find a condition on AAPL')).toBeTruthy();
    expect(await screen.findByText('Running: 40.00% done')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Stop' }));
    await waitFor(() => {
      expect(calls).toContainEqual({ method: 'DELETE', path: '/api/planner/jobs/j1' });
    });
    run = { ...run, finished: 'x', error: 'Stopped' };
    expect(await screen.findByText('Ended without a result: Stopped')).toBeTruthy();
  });

  it('says when a run is no longer in the log, and stops asking for it', async () => {
    job = { ...job, state: 'done', done_pct: 100 };
    run = { ...run, id: 'pruned' };
    show(RESEARCH);
    expect(
      await screen.findByText('This run is no longer in the research agent’s log'),
    ).toBeTruthy();
    const asked = () => calls.length;
    await new Promise((r) => setTimeout(r, 1500));
    const before = asked();
    await new Promise((r) => setTimeout(r, 1500));
    expect(asked()).toBe(before);
  });

  it('does not take a log cached before the run for a pruned run', async () => {
    job = { ...job, state: 'failed', done_pct: 10 };
    run = { ...run, finished: 'x', error: 'No symbol of the set could be read' };
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false, staleTime: 60_000 } },
    });
    client.setQueryData(AGENT_LOG_KEY, { runs: [], proposals: [] }); // read before the run
    showWith(client, RESEARCH);
    expect(
      await screen.findByText(
        'Ended without a result: No symbol of the set could be read',
        {},
        {
          timeout: 3000,
        },
      ),
    ).toBeTruthy();
  });

  it('does not take a failed read of the log for a pruned run', async () => {
    job = { ...job, state: 'done', done_pct: 100 };
    let fail = true;
    stubLog(() => {
      if (fail) return Promise.resolve(new Response('{"detail":"busy"}', { status: 503 }));
      return jsonResponse({
        runs: [{ ...run, finished: 'x', family: { candidates: 5 } }],
        proposals,
      });
    });
    show(RESEARCH);
    await new Promise((r) => setTimeout(r, 300));
    expect(screen.queryByText(/no longer in the research agent/)).toBeNull();
    fail = false;
    expect(await screen.findByText(/Done: 5 candidates/, {}, { timeout: 3000 })).toBeTruthy();
  });

  it('says so when a run proposes nothing', async () => {
    job = { ...job, state: 'done', done_pct: 100 };
    run = { ...run, finished: 'x', family: { candidates: 50 }, studied: 1 };
    show(RESEARCH);
    expect(await screen.findByText(/that is the honest answer/)).toBeTruthy();
    expect(screen.getByText(/Done: 50 candidates on 1 symbol, 0 survivors/)).toBeTruthy();
  });

  it('applies a survivor through NT7’s Approve as one step, and Undo sets it back', async () => {
    job = { ...job, state: 'done', done_pct: 100 };
    run = { ...run, finished: 'x', proposals: ['p1'], family: { candidates: 100 }, studied: 1 };
    proposals = [SURVIVOR];
    show(RESEARCH);
    const survivor = await screen.findByRole('article', { name: 'Survivor: RSI 14 below 30' });
    expect(survivor.textContent).toContain('+0.40%');
    expect(survivor.textContent).toContain('from the research run');
    fireEvent.click(screen.getByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(useHistoryStore.getState().past).toHaveLength(1);
    });
    const decided = () =>
      calls.filter((c) => c.path === '/api/research/agent/proposals/p1').map((c) => c.body);
    expect(decided()).toEqual([{ state: 'approved' }]);
    expect(useUiStore.getState().toast?.message).toBe('Applied: watch “RSI 14 below 30”');
    toastUndo();
    await waitFor(() => {
      expect(decided()).toEqual([{ state: 'approved' }, { state: 'proposed' }]);
    });
  });

  it('dismisses a survivor, still counted', async () => {
    job = { ...job, state: 'done', done_pct: 100 };
    run = { ...run, finished: 'x', proposals: ['p1'], family: { candidates: 100 }, studied: 1 };
    proposals = [SURVIVOR];
    show(RESEARCH);
    fireEvent.click(await screen.findByRole('button', { name: 'Dismiss' }));
    fireEvent.change(screen.getByLabelText(/^Why, in your words/), {
      target: { value: 'too few trades' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss the survivor' }));
    expect(await screen.findByText('Dismissed (still counted).')).toBeTruthy();
    expect(calls.filter((c) => c.path.endsWith('/proposals/p1')).map((c) => c.body)).toEqual([
      { state: 'dismissed', reason: 'too few trades' },
    ]);
    expect(useHistoryStore.getState().past).toHaveLength(0);
  });
});
