import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';

import { parseEvents, type ChatMessage, type ChatProposal } from '../api/chat.ts';
import { removeClaudeDrawings } from '../components/drawingRemoval.ts';
import { setSymbolNames } from '../components/symbolName.ts';
import type { Drawing } from '../drawings/types.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useHistoryStore } from '../store/historyStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useScreenerDraft } from '../store/screenerDraftStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { INDICATORS, jsonResponse, stubApi } from '../test/render.tsx';
import { ChatMessageView } from './ChatMessageView.tsx';
import { markCard, useLiveChat } from './liveChat.ts';

const CONVERSATION = 7;
const kept: { id: string; state: string }[] = [];
const alerts: { method: string; path: string }[] = [];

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

const LINE: Drawing = {
  id: 'claude-1',
  type: 'horizontal_line',
  points: [{ time: 1_700_000_000, price: 187.5 }],
  style: { line_color: '#2962FF', line_width: 2, line_style: 'dashed' },
  props: {},
  locked: false,
  hidden: false,
  z: 0,
  created_at: '',
  updated_at: '',
  author: 'claude',
};
const MINE: Drawing = { ...LINE, id: 'mine', style: { ...LINE.style, line_style: 'solid' } };
delete MINE.author;

const DRAWING = card({ kind: 'drawing', symbol: 'AAPL', body: { symbol: 'AAPL', drawing: LINE } });
const INDICATOR = card({
  kind: 'indicator',
  body: { id: 'sma', params: { length: 20 } },
  basis: [
    { label: 'Last', value: 187.4512, tool: 'quotes' },
    { label: 'Guess', value: 190, tool: null },
  ],
});
const ALERT_BODY = {
  symbol: 'AAPL',
  title: 'Above 200',
  trigger: 'once',
  active: true,
  rule: { kind: 'price', direction: 'crossing_up', level: 200 },
};
const ALERT = card({ kind: 'alert', symbol: 'AAPL', body: ALERT_BODY });
const ROW = { left: { field: 'change_pct', ago: 0 }, op: 'gt', right: { value: 2, ago: 0 } };
const SCREEN = card({
  kind: 'screen',
  body: {
    filters: { indicators: [], groups: [{ op: 'and', rows: [ROW] }] },
    source: { universe: 'trading' },
  },
});
const STRATEGY_RULES = {
  kind: 'rules',
  profile: 'position',
  indicators: [{ id: 'sma', params: { length: 20 }, interval: null }],
  long: { entry: [[]], exit: [] },
  short: { entry: [], exit: [] },
  filters: [],
};
const STRATEGY = card({
  kind: 'strategy',
  symbol: 'MSFT',
  body: {
    name: 'SMA cross',
    strategy: STRATEGY_RULES,
    run: { symbol: 'MSFT', interval: null, start: null, end: null },
  },
});
const PAGE = card({ kind: 'page', body: { learn: 'guide-skills#the-chat-panel' } });

function answer(...proposals: ChatProposal[]): ChatMessage {
  return {
    role: 'assistant',
    at: 1,
    screen: false,
    stopped: false,
    parts: proposals.map((proposal) => ({ kind: 'proposal', proposal })),
  };
}

function show(...proposals: ChatProposal[]) {
  const message = answer(...proposals);
  useLiveChat.setState({ messages: [message], loaded: CONVERSATION, streaming: false });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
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

beforeEach(() => {
  kept.length = 0;
  alerts.length = 0;
  useIndicatorStore.setState(useIndicatorStore.getInitialState(), true);
  useHistoryStore.setState(useHistoryStore.getInitialState(), true);
  useUiStore.setState(useUiStore.getInitialState(), true);
  useScreenerDraft.setState(useScreenerDraft.getInitialState(), true);
  useStrategyStore.setState(useStrategyStore.getInitialState(), true);
  useChartStore.setState(useChartStore.getInitialState(), true);
  useLiveChat.setState(useLiveChat.getInitialState(), true);
  useMyDefaults.setState(useMyDefaults.getInitialState(), true);
  useDrawingStore.setState(useDrawingStore.getInitialState());
  useDrawingStore.getState().load('AAPL', 1, [MINE]);
  useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
  useSettingsStore.setState(useSettingsStore.getInitialState());
  stubApi({
    '/api/indicators': { body: INDICATORS },
    ...Object.fromEntries(
      ['drawing', 'indicator', 'alert', 'screen', 'strategy'].map((kind) => [
        `/api/assistant/conversations/${String(CONVERSATION)}/proposals/toolu_${kind}`,
        (_u: URL, init?: RequestInit) => {
          const { state } = JSON.parse(init?.body as string) as { state: string };
          kept.push({ id: `toolu_${kind}`, state });
          return jsonResponse({});
        },
      ]),
    ),
    '/api/alerts': (_u, init) => {
      alerts.push({ method: init?.method ?? 'GET', path: '/api/alerts' });
      return jsonResponse({ ...ALERT_BODY, id: `a${String(alerts.length)}`, fired: 0 }, 201);
    },
    ...Object.fromEntries(
      ['/api/alerts/a1', '/api/alerts/a2'].map((path) => [
        path,
        (_u: URL, init?: RequestInit) => {
          alerts.push({ method: init?.method ?? 'GET', path });
          return Promise.resolve(new Response(null, { status: 204 }));
        },
      ]),
    ),
  });
});

describe('a proposal card', () => {
  it('shows what changes, the reason and each number with its tool', async () => {
    show(INDICATOR);
    expect(
      await screen.findByText('Add Simple Moving Average (length 20) to the chart'),
    ).toBeTruthy();
    expect(screen.getByText('Because.')).toBeTruthy();
    expect(screen.getByText(/Last: 187\.45/).textContent).toContain('· from quotes');
    expect(screen.getByText(/Guess: 190\.00/).textContent).toContain('· not from a tool');
  });

  it('applies an indicator as one step, and Undo puts the chart back exactly', async () => {
    useIndicatorStore.getState().add('ema', { length: 9 });
    const before = useIndicatorStore.getState().instances;
    show(INDICATOR);
    fireEvent.click(await screen.findByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(stateOf(INDICATOR.id)).toBe('applied');
    });
    const after = useIndicatorStore.getState().instances;
    expect(after.map((i) => i.id)).toEqual(['ema', 'sma']);
    expect(after[1]?.params['length']).toBe(20);
    expect(useHistoryStore.getState().past).toHaveLength(1);
    expect(useUiStore.getState().toast?.message).toMatch(/^Applied: Add Simple Moving Average/);
    toastUndo();
    expect(useIndicatorStore.getState().instances).toBe(before);
    expect(stateOf(INDICATOR.id)).toBe('proposed');
    act(() => {
      useHistoryStore.getState().redo();
    });
    expect(useIndicatorStore.getState().instances).toBe(after);
    expect(stateOf(INDICATOR.id)).toBe('applied');
    await waitFor(() => {
      expect(kept.map((k) => k.state)).toEqual(['applied', 'proposed', 'applied']);
    });
  });

  it('keeps two quick Applies as two steps', async () => {
    show(DRAWING, INDICATOR);
    for (const apply of await screen.findAllByRole('button', { name: 'Apply' })) {
      fireEvent.click(apply);
    }
    await waitFor(() => {
      expect(useHistoryStore.getState().past).toHaveLength(2);
    });
  });

  it('dismisses a card and keeps it', async () => {
    show(DRAWING);
    fireEvent.click(await screen.findByRole('button', { name: 'Dismiss' }));
    expect(stateOf(DRAWING.id)).toBe('dismissed');
    expect(await screen.findByText('Dismissed.')).toBeTruthy();
    await waitFor(() => {
      expect(kept).toEqual([{ id: 'toolu_drawing', state: 'dismissed' }]);
    });
  });

  it('says when a card’s state was not kept, so a reload showing Apply is no surprise', async () => {
    const path = `/api/assistant/conversations/${String(CONVERSATION)}/proposals/toolu_drawing`;
    stubApi({ [path]: () => jsonResponse({ detail: 'boom' }, 500) });
    show(DRAWING);
    fireEvent.click(await screen.findByRole('button', { name: 'Dismiss' }));
    await waitFor(() => {
      expect(useLiveChat.getState().error).toMatch(/^The card's dismissed state was not kept/);
    });
  });

  it('a state that failed is not sent over a newer one that was kept', async () => {
    const path = `/api/assistant/conversations/${String(CONVERSATION)}/proposals/toolu_drawing`;
    const sent: string[] = [];
    let fail = true;
    stubApi({
      [path]: (_u: URL, init?: RequestInit) => {
        sent.push((JSON.parse(init?.body as string) as { state: string }).state);
        return fail ? jsonResponse({ detail: 'boom' }, 503) : jsonResponse({});
      },
    });
    show(DRAWING);
    fireEvent.click(await screen.findByRole('button', { name: 'Dismiss' }));
    await waitFor(() => {
      expect(useLiveChat.getState().error).toMatch(/not kept/);
    });
    fail = false;
    act(() => {
      markCard(CONVERSATION, DRAWING.id, 'proposed');
    });
    await waitFor(() => {
      expect(sent).toEqual(['dismissed', 'proposed']);
    });
  });

  it('draws a dashed line marked as Claude’s, and Undo takes it off', async () => {
    show(DRAWING);
    expect(await screen.findByText('Draw a horizontal line at 187.50 on AAPL')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(useDrawingStore.getState().drawings).toHaveLength(2);
    });
    expect(useDrawingStore.getState().drawings[1]?.author).toBe('claude');
    toastUndo();
    expect(useDrawingStore.getState().drawings.map((d) => d.id)).toEqual(['mine']);
  });

  it('offers to open a symbol not on the chart before Apply', async () => {
    useChartStore.setState({ symbol: 'MSFT' });
    useDrawingStore.getState().load('MSFT', 1, []);
    show(DRAWING);
    fireEvent.click(await screen.findByRole('button', { name: 'Open AAPL' }));
    expect(useChartStore.getState().symbol).toBe('AAPL');
    expect(screen.queryByRole('button', { name: 'Apply' })).toBeNull();
    act(() => {
      useDrawingStore.getState().load('AAPL', 1, [MINE]);
    });
    expect(await screen.findByRole('button', { name: 'Apply' })).toBeTruthy();
  });

  it("writes the symbol's name, and opens the symbol (FL1)", async () => {
    setSymbolNames([{ symbol: 'BTC-USD', display: 'BTC' }]);
    show({ ...DRAWING, symbol: 'BTC-USD', body: { symbol: 'BTC-USD', drawing: LINE } });
    expect(await screen.findByText(/^Draw a .* on BTC$/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Open BTC' }));
    expect(useChartStore.getState().symbol).toBe('BTC-USD');
  });

  it('adds an alert through the alerts endpoint, and Undo deletes it', async () => {
    show(ALERT);
    fireEvent.click(await screen.findByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(stateOf(ALERT.id)).toBe('applied');
    });
    expect(alerts).toEqual([{ method: 'POST', path: '/api/alerts' }]);
    toastUndo();
    await waitFor(() => {
      expect(alerts.at(-1)).toEqual({ method: 'DELETE', path: '/api/alerts/a1' });
    });
    expect(stateOf(ALERT.id)).toBe('proposed');
  });

  it('an Undo right after a Redo deletes the alert the Redo made', async () => {
    show(ALERT);
    fireEvent.click(await screen.findByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(stateOf(ALERT.id)).toBe('applied');
    });
    toastUndo();
    act(() => {
      useHistoryStore.getState().redo();
      useHistoryStore.getState().undo();
    });
    await waitFor(() => {
      expect(alerts.at(-1)).toEqual({ method: 'DELETE', path: '/api/alerts/a2' });
    });
  });

  it('loads screener rows and opens the screener; Undo puts the last rows back', async () => {
    const before = useScreenerDraft.getState().groups;
    show(SCREEN);
    fireEvent.click(await screen.findByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(useUiStore.getState().view).toBe('screener');
    });
    expect(useScreenerDraft.getState().groups[0]?.rows[0]?.op).toBe('gt');
    toastUndo();
    expect(useScreenerDraft.getState().groups).toBe(before);
  });

  it('opens a strategy in the Strategy tab as one step; Undo restores the chart and strategy', async () => {
    show(STRATEGY);
    fireEvent.click(await screen.findByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(useStrategyStore.getState().current?.name).toBe('SMA cross');
    });
    expect(useStrategyStore.getState().current?.source).toBe('claude');
    expect(useChartStore.getState().symbol).toBe('MSFT');
    expect(useUiStore.getState().sidebarTab).toBe('strategy');
    expect(useHistoryStore.getState().past).toHaveLength(1);
    toastUndo();
    expect(useChartStore.getState().symbol).toBe('AAPL');
    expect(useStrategyStore.getState().current).toBeNull();
  });

  it('opens a page without a step, the card staying open', async () => {
    show(PAGE);
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    expect(useUiStore.getState().learnFor).toBe('page:guide-skills#the-chat-panel');
    expect(useHistoryStore.getState().past).toHaveLength(0);
    expect(stateOf(PAGE.id)).toBe('proposed');
  });

  it('shows a refused proposal with its reason and no Apply', async () => {
    show(card({ kind: 'indicator', state: 'refused', error: 'length: must be at least 1' }));
    expect(await screen.findByText('Refused: length: must be at least 1')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Apply' })).toBeNull();
  });

  it('refuses an indicator past twenty on the chart', async () => {
    for (let i = 0; i < 20; i += 1) useIndicatorStore.getState().add('sma', { length: i + 2 });
    show(INDICATOR);
    const apply = await screen.findByRole('button', { name: 'Apply' });
    expect(apply.hasAttribute('disabled')).toBe(true);
    expect(screen.getByText(/20 indicators, the maximum/)).toBeTruthy();
  });

  it('waits while an answer streams', async () => {
    show(INDICATOR);
    act(() => {
      useLiveChat.setState({ streaming: true });
    });
    expect((await screen.findByRole('button', { name: 'Apply' })).hasAttribute('disabled')).toBe(
      true,
    );
  });
});

describe('Undo after Apply', () => {
  it('puts an edited saved strategy back as it was, unsaved changes and all', async () => {
    const edited = {
      source: 'saved' as const,
      name: 'Mine',
      revision: 2,
      strategy: STRATEGY_RULES as never,
      pristine: { ...STRATEGY_RULES, indicators: [] } as never,
    };
    useStrategyStore.setState({ profile: 'position', current: edited, show: true });
    show(STRATEGY);
    fireEvent.click(await screen.findByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(useStrategyStore.getState().current?.name).toBe('SMA cross');
    });
    toastUndo();
    expect(useStrategyStore.getState().current).toBe(edited);
    expect(useStrategyStore.getState().show).toBe(true);
  });

  it('adds an indicator with the card’s parameters, not my default’s', async () => {
    useMyDefaults.setState({ indicators: { sma: { params: { length: 50 }, styles: {} } } });
    show(card({ kind: 'indicator', body: { id: 'sma', params: {} } }));
    fireEvent.click(await screen.findByRole('button', { name: 'Apply' }));
    await waitFor(() => {
      expect(useIndicatorStore.getState().instances).toHaveLength(1);
    });
    expect(useIndicatorStore.getState().instances[0]?.params['length']).toBe(9);
  });
});

describe('Claude’s drawings', () => {
  it('are all removed at once on this symbol, as one step with Undo', () => {
    useDrawingStore.getState().load('AAPL', 1, [MINE, LINE, { ...LINE, id: 'claude-2' }]);
    useSettingsStore.setState({
      general: { ...useSettingsStore.getState().general, confirm: 'never' },
    });
    removeClaudeDrawings(new QueryClient());
    expect(useDrawingStore.getState().drawings.map((d) => d.id)).toEqual(['mine']);
    expect(useUiStore.getState().toast?.message).toBe('Removed 2 Claude drawings');
    act(() => {
      useDrawingStore.getState().add({ ...MINE, id: 'drawn-since' });
    });
    toastUndo();
    expect(useDrawingStore.getState().drawings.map((d) => d.id)).toEqual([
      'mine',
      'claude-1',
      'claude-2',
      'drawn-since',
    ]);
  });
});

describe('the stream', () => {
  it('reads a proposal event', () => {
    const raw = `event: proposal\ndata: ${JSON.stringify(INDICATOR)}\n\n`;
    expect(parseEvents(raw).events).toEqual([{ name: 'proposal', data: INDICATOR }]);
  });
});
