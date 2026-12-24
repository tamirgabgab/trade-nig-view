import type { QueryClient } from '@tanstack/react-query';

import {
  createAgent,
  deleteAgentById,
  runAgent,
  type AgentDefinition,
  type AgentOrigin,
} from '../api/agents.ts';
import { alertActions, type AlertBody } from '../api/alerts.ts';
import type { ChatProposal } from '../api/chat.ts';
import { errorText } from '../api/client.ts';
import { INDICATOR_LIST, type IndicatorInfo, type Params } from '../api/indicators.ts';
import type { ScreenFilters, ScreenSource } from '../api/screens.ts';
import type { AgentRequest } from '../api/researchAgent.ts';
import type { Strategy } from '../api/strategies.ts';
import { addIndicator } from '../components/indicatorActions.ts';
import { format, plural } from '../components/formatNumber.ts';
import { symbolName } from '../components/symbolName.ts';
import { TOOL_LABELS } from '../drawings/manager.ts';
import type { Drawing } from '../drawings/types.ts';
import { fromFilters } from '../screener/screenDraft.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import {
  pushStep,
  useHistoryStore,
  withoutRecording,
  type HistoryEntry,
  type StepHooks,
} from '../store/historyStore.ts';
import { useIndicatorStore, MAX_INSTANCES } from '../store/indicatorStore.ts';
import { useScreenerDraft } from '../store/screenerDraftStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { PAGE_PREFIX, useUiStore, type View } from '../store/uiStore.ts';
import type { Interval } from '../api/bars.ts';

/**
 * A chat proposal's card (XY10, ADR 0183): what it changes, in words, and its Apply. The body was
 * checked by the backend with the screen's own models; Apply goes through the stores and endpoints
 * the screen uses (no second write path) as one undo step of its own, and a toast says what
 * changed, with Undo. Opening a page is not a step (it changes nothing).
 */

// The bodies by kind, as `app.assistant.proposals` builds them (checked there).
interface DrawingBody {
  symbol: string;
  drawing: Drawing;
}
interface IndicatorBody {
  id: string;
  params: Params;
}
interface ScreenBody {
  filters: ScreenFilters;
  source: ScreenSource;
}
interface Run {
  symbol: string | null;
  interval: Interval | null;
  start: string | null;
  end: string | null;
}
interface StrategyBody {
  name: string;
  strategy: Strategy;
  run: Run;
}
interface PageBody {
  view?: View;
  learn?: string;
}
/** XY11: a research run the card follows (NT7's job and run). */
export interface ResearchBody {
  run: string;
  job: string;
  request: AgentRequest;
}
/** One part of a record (fractions; null: not enough returns). */
export interface RecordPart {
  days: number;
  total_return: number | null;
  sharpe: number | null;
  max_drawdown: number | null;
}
interface RecordSide {
  out_of_sample: RecordPart;
  holdout: RecordPart;
}
/** XY11: a paper agent's variant against the agent, on its models' records. */
export interface AgentBody {
  agent_name: string;
  live: boolean;
  name: string;
  definition: AgentDefinition;
  origin: AgentOrigin;
  compared: {
    current: RecordSide;
    proposed: RecordSide;
    holdout_from: string;
    days: number[];
    current_curve: number[];
    proposed_curve: number[];
    exact: boolean;
    sharpe: number;
    variants: number;
    dsr: number | null;
  };
}

// eslint-disable-next-line @typescript-eslint/no-unnecessary-type-parameters -- the kind's body, checked by the backend
export const bodyOf = <T>(p: ChatProposal): T => p.body as T;

function sourceText(source: ScreenSource): string {
  return source.watchlist ? `the watchlist ${source.watchlist}` : 'the trading universe';
}

/** A research run's set in words. */
export function setText(set: AgentRequest['set']): string {
  switch (set.kind) {
    case 'research':
      return 'the research universe';
    case 'universe':
      return 'the trading universe';
    case 'watchlist':
      return `the watchlist ${set.watchlist ?? ''}`;
    case 'symbols':
      return (set.symbols ?? []).map(symbolName).join(', ');
  }
}

/** What Apply changes, in one line (every number through `format`). */
export function proposalTitle(p: ChatProposal, indicators?: readonly IndicatorInfo[]): string {
  if (p.state === 'refused' || p.body === null || p.body === undefined) {
    return `A ${p.kind} Claude proposed`;
  }
  switch (p.kind) {
    case 'drawing': {
      const { symbol, drawing } = bodyOf<DrawingBody>(p);
      const level = drawing.type === 'horizontal_line' || drawing.type === 'horizontal_ray';
      const at = level ? ` at ${format(drawing.points[0]?.price, 'price')}` : '';
      return `Draw a ${TOOL_LABELS[drawing.type].toLowerCase()}${at} on ${symbolName(symbol)}`;
    }
    case 'indicator': {
      const { id, params } = bodyOf<IndicatorBody>(p);
      const name = indicators?.find((i) => i.id === id)?.name ?? id;
      const values = Object.entries(params).map(([k, v]) =>
        typeof v === 'number'
          ? `${k} ${format(v, Number.isInteger(v) ? 'count' : 'number')}`
          : `${k} ${String(v)}`,
      );
      return `Add ${name}${values.length > 0 ? ` (${values.join(', ')})` : ''} to the chart`;
    }
    case 'alert':
    case 'watcher': {
      const body = bodyOf<AlertBody>(p);
      return `Add the ${p.kind} “${body.title}” on ${symbolName(body.symbol)}`;
    }
    case 'research':
      return `Find a condition on ${setText(bodyOf<ResearchBody>(p).request.set)}`;
    case 'agent': {
      const body = bodyOf<AgentBody>(p);
      return `Create “${body.name}”, a variant of ${body.agent_name}`;
    }
    case 'screen': {
      const { filters, source } = bodyOf<ScreenBody>(p);
      const rows = (filters.groups ?? []).reduce((n, g) => n + g.rows.length, 0);
      return `Load ${plural(rows, 'screener row')} on ${sourceText(source)}`;
    }
    case 'strategy': {
      const { name, run } = bodyOf<StrategyBody>(p);
      return `Open the strategy “${name}”${run.symbol ? ` on ${symbolName(run.symbol)}` : ''}`;
    }
    case 'page': {
      const { view, learn } = bodyOf<PageBody>(p);
      return view ? `Open the ${view} view` : `Open the page ${learn ?? ''}`;
    }
  }
}

/** Undo `entry` from its toast: only while it is the last step, so nothing after it is lost. */
function undoStep(entry: HistoryEntry): void {
  const history = useHistoryStore.getState();
  if (history.past.at(-1) === entry) history.undo();
  else useUiStore.getState().showToast('Undo the later changes first (Ctrl+Z)');
}

/** One undo step of an Apply, and its toast with Undo. */
export function step(entry: HistoryEntry, title: string): void {
  pushStep(entry);
  useUiStore.getState().showToast(`Applied: ${title}`, () => {
    undoStep(entry);
  });
}

/** A drawing's symbol when it is not the chart's (its card offers Open first), else null. */
export function elsewhere(p: ChatProposal): string | null {
  if (p.kind !== 'drawing') return null;
  const { symbol } = bodyOf<DrawingBody>(p);
  return useDrawingStore.getState().symbol === symbol ? null : symbol;
}

/** Why Apply cannot run now (the card says it), or null. */
export function blocked(p: ChatProposal): string | null {
  const other = elsewhere(p);
  if (other !== null) return `Open ${other} first`;
  if (p.kind === 'indicator' && useIndicatorStore.getState().instances.length >= MAX_INSTANCES) {
    return `The chart has ${String(MAX_INSTANCES)} indicators, the maximum: remove one first`;
  }
  return null;
}

/**
 * Apply a proposal; `hooks` follow its step's Undo and Redo. Resolves true once it is applied,
 * false when it could not be (the toast says why).
 */
export async function applyProposal(
  p: ChatProposal,
  client: QueryClient,
  hooks: StepHooks,
): Promise<boolean> {
  const ui = useUiStore.getState();
  const why = blocked(p);
  if (why !== null) {
    ui.showToast(why);
    return false;
  }
  const title = proposalTitle(p, client.getQueryData<IndicatorInfo[]>(INDICATOR_LIST.queryKey));
  switch (p.kind) {
    case 'drawing': {
      const { symbol, drawing } = bodyOf<DrawingBody>(p);
      const store = useDrawingStore.getState();
      const before = store.drawings;
      withoutRecording(() => {
        store.add(drawing);
      });
      step(
        { kind: 'drawings', symbol, before, after: useDrawingStore.getState().drawings, hooks },
        title,
      );
      return true;
    }
    case 'indicator': {
      const { id, params } = bodyOf<IndicatorBody>(p);
      const spec = (await client.query({ ...INDICATOR_LIST, retry: false })).find(
        (i) => i.id === id,
      );
      if (spec === undefined) {
        ui.showToast(`No indicator ${id} in this version`);
        return false;
      }
      const before = useIndicatorStore.getState().instances;
      const added = { yes: false };
      withoutRecording(() => {
        added.yes = addIndicator(spec, params, false);
      });
      if (!added.yes) return false;
      step(
        { kind: 'indicators', before, after: useIndicatorStore.getState().instances, hooks },
        title,
      );
      return true;
    }
    case 'alert':
    case 'watcher': {
      const body = bodyOf<AlertBody>(p);
      const actions = alertActions(client);
      const failed = (e: unknown) => {
        ui.showError(`The alert could not be changed (${errorText(e)})`);
      };
      // The id as a promise: an Undo right after a Redo removes the alert the Redo makes.
      let id: Promise<string>;
      try {
        id = Promise.resolve((await actions.create(body)).id);
      } catch (e) {
        failed(e);
        return false;
      }
      step(
        {
          kind: 'action',
          undo: () => {
            id.then((made) => actions.remove(made)).catch(failed);
          },
          redo: () => {
            id = actions.create(body).then((a) => a.id);
            id.catch(failed);
          },
          hooks,
        },
        title,
      );
      return true;
    }
    case 'screen': {
      const { filters, source } = bodyOf<ScreenBody>(p);
      const draft = useScreenerDraft.getState();
      const before = { groups: draft.groups, source: draft.source };
      const groups = fromFilters(filters);
      const load = (g: typeof groups, s: ScreenSource) => () => {
        useScreenerDraft.getState().load(g, s);
        useUiStore.getState().setView('screener');
      };
      load(groups, source)();
      step(
        {
          kind: 'action',
          undo: load(before.groups, before.source),
          redo: load(groups, source),
          hooks,
        },
        title,
      );
      return true;
    }
    case 'strategy': {
      const { name, strategy, run } = bodyOf<StrategyBody>(p);
      const chart = useChartStore.getState();
      const { profile, current, show } = useStrategyStore.getState();
      const before = { profile, current, show, symbol: chart.symbol, interval: chart.interval };
      const range = { start: run.start, until: run.end };
      const open = () => {
        withoutRecording(() => {
          const c = useChartStore.getState();
          if (run.symbol !== null) c.setSymbol(run.symbol);
          if (run.interval !== null) useChartStore.getState().setInterval(run.interval);
          const s = useStrategyStore.getState();
          s.setProfile(strategy.profile);
          s.choose({ source: 'claude', name, revision: 0, strategy, range });
        });
        useUiStore.getState().setView('chart');
        useUiStore.getState().openSidebar('strategy');
      };
      const back = () => {
        withoutRecording(() => {
          useChartStore.getState().setSymbol(before.symbol);
          if (useChartStore.getState().interval !== before.interval) {
            useChartStore.getState().setInterval(before.interval);
          }
          // As it was (`choose` would make an edited saved strategy look unchanged).
          useStrategyStore.setState({
            profile: before.profile,
            current: before.current,
            show: before.show,
          });
        });
      };
      open();
      step({ kind: 'action', undo: back, redo: open, hooks }, title);
      return true;
    }
    case 'page': {
      const { view, learn } = bodyOf<PageBody>(p);
      if (view !== undefined) ui.setView(view);
      else if (learn !== undefined) ui.openLearn(`${PAGE_PREFIX}${learn}`);
      return false; // it changes nothing: no step, the card stays open
    }
    case 'agent':
      return applyAgent(bodyOf<AgentBody>(p), client, hooks, title);
    case 'research':
      return false; // its survivors are applied on its card (`ResearchRunCard`)
  }
}

/**
 * A variant (XY11): the form's own endpoints, on paper. Create it with its origin (one more trial
 * of its agent) and run it once (its journal's `start` row names the agent and the card); Undo
 * deletes it with its journal, Redo creates it again.
 */
async function applyAgent(
  body: AgentBody,
  client: QueryClient,
  hooks: StepHooks,
  title: string,
): Promise<boolean> {
  const ui = useUiStore.getState();
  const failed = (e: unknown) => {
    ui.showError(`The paper agent could not be changed (${errorText(e)})`);
  };
  const refresh = () => client.invalidateQueries({ queryKey: ['agents'] });
  const make = async () => {
    const agent = await createAgent(body.name, body.definition, body.origin);
    try {
      await runAgent(agent.id);
    } catch (e) {
      await deleteAgentById(agent.id).catch(() => undefined); // no draft left behind
      throw e;
    }
    void refresh();
    return agent.id;
  };
  // The id as a promise: an Undo right after a Redo deletes the variant the Redo makes.
  let id: Promise<string>;
  try {
    id = Promise.resolve(await make());
  } catch (e) {
    failed(e);
    return false;
  }
  step(
    {
      kind: 'action',
      undo: () => {
        id.then((made) => deleteAgentById(made)).then(refresh, failed);
      },
      redo: () => {
        id = make();
        id.catch(failed);
      },
      hooks,
    },
    title,
  );
  return true;
}
