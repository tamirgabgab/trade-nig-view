import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query';

import type { CostSettings } from './backtest.ts';
import { apiDelete, apiGet, apiPost, isRecord, type Schemas } from './client.ts';
import type { ProfileId } from './strategies.ts';

/**
 * The Agents view's data (AG1b, ADR 0089): each profile's board of recommendations, and the paper
 * agents (AG0) with their runs and journals. Paper only: nothing here sends an order anywhere.
 */

export type Board = Schemas['BoardOut'];
export type Ticket = Schemas['Ticket'];
export type Agent = Schemas['AgentOut'];
export type AgentDefinition = Schemas['AgentDefinition'];
export type AgentRun = Schemas['AgentRunResponse'];
export type JournalRow = Schemas['JournalRow'];
export type SavedModel = Schemas['SavedModel'];
export type Reconciliation = Schemas['Report'];
export type Difference = Schemas['Difference'];

/** A response checked for a key it must have (the caller reads it as the schema's type). */
function need(body: unknown, key: string, what: string): Record<string, unknown> {
  if (!isRecord(body) || !(key in body)) throw new Error(`Unexpected ${what} response`);
  return body;
}

function listOf(body: unknown, what: string): unknown[] {
  if (!Array.isArray(body)) throw new Error(`Unexpected ${what} response`);
  return body as unknown[];
}

export interface BoardQuery {
  profile: ProfileId;
  /** null: the newest. */
  model: string | null;
  capital: number;
  /** 'YYYY-MM-DD'; null: the last closed bar now. */
  asOf: string | null;
}

function boardPath({ profile, model, capital, asOf }: BoardQuery): string {
  const params = new URLSearchParams({ capital: String(capital) });
  if (model !== null) params.set('model', model);
  if (asOf !== null) params.set('as_of', asOf);
  return `/recommendations/${encodeURIComponent(profile)}?${params.toString()}`;
}

export const useBoard = (query: BoardQuery, enabled = true) =>
  useQuery({
    queryKey: ['recommendations', query],
    queryFn: () => apiGet(boardPath(query), (b) => need(b, 'tickets', 'board') as unknown as Board),
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    enabled,
  });

export const useAgents = () =>
  useQuery({
    queryKey: ['agents'],
    queryFn: () => apiGet('/agents', (b) => listOf(b, 'agents') as Agent[]),
  });

const agentPath = (id: string) => `/agents/${encodeURIComponent(id)}`;

/** A started agent as its last run left it (nothing written); null for a draft. */
export const useAgentView = (agent: Agent | null) =>
  useQuery({
    queryKey: ['agent-run', agent?.id, agent?.revision],
    queryFn: () =>
      apiGet(
        `${agentPath(agent?.id ?? '')}/run`,
        (b) => need(b, 'equity', 'agent') as unknown as AgentRun,
      ),
    enabled: agent !== null && agent.hash !== null && agent.hash !== undefined,
  });

export const useAgentJournal = (agent: Agent | null) =>
  useQuery({
    queryKey: ['agent-journal', agent?.id],
    queryFn: () =>
      apiGet(`${agentPath(agent?.id ?? '')}/journal`, (b) => listOf(b, 'journal') as JournalRow[]),
    enabled: agent !== null,
  });

const reconcileKey = (id: string) => ['agent-reconcile', id];
const report = (b: unknown) =>
  need(b, 'differences', 'reconciliation') as unknown as Reconciliation;

/** A forward agent's (an account's) last reconciliation (AG3, ADR 0092); null: none yet. */
export const useReconciliation = (id: string, enabled = true) =>
  useQuery({
    queryKey: reconcileKey(id),
    queryFn: () => apiGet(`${agentPath(id)}/reconcile`, (b) => (b === null ? null : report(b))),
    refetchInterval: 60_000, // the service's daily one shows within a minute
    enabled,
  });

/** The tab's label: its unexplained differences counted (no notification). */
export function useReconciliationLabel(id: string, enabled = true): string {
  const unexplained = useReconciliation(id, enabled).data?.unexplained ?? 0;
  return unexplained > 0 ? `Reconciliation (${String(unexplained)} unexplained)` : 'Reconciliation';
}

/** Reconcile now: the report is shown at once. */
export function useReconcile(id: string) {
  const client = useQueryClient();
  return () =>
    apiPost(`${agentPath(id)}/reconcile`, null, report).then((made) => {
      client.setQueryData(reconcileKey(id), made);
      return made;
    });
}

/** Run the agent to its end (a replay) or to now (forward): its journal takes what is new. */
export const runAgent = (id: string) =>
  apiPost(
    `${agentPath(id)}/run`,
    { cursor: null },
    (b) => need(b, 'equity', 'run') as unknown as AgentRun,
  );

export type AgentOrigin = Schemas['AgentOrigin'];

/** The backend fills in the settings the panel does not set (`decide_after`, ...). A variant the
 *  chat proposed (XY11) carries its origin: one more trial of the agent it changes. */
export const createAgent = (
  name: string,
  definition: AgentDefinition | (Omit<AgentDefinition, 'settings'> & { settings: CostSettings }),
  origin: AgentOrigin | null = null,
) =>
  apiPost(
    '/agents',
    { name, definition, origin },
    (b) => need(b, 'id', 'agent') as unknown as Agent,
  );

export const deleteAgent = (agent: Agent) => apiDelete(agentPath(agent.id), agent.revision);

/** Delete an agent by its id at its revision now (a run since its creation moved it). */
export const deleteAgentById = async (id: string) =>
  deleteAgent(await apiGet(agentPath(id), (b) => need(b, 'id', 'agent') as unknown as Agent));

/** A saved model's data: the symbols it was validated on (empty for a strategy of the user's). */
export const fetchModel = (name: string) =>
  apiGet(`/strategies/${encodeURIComponent(name)}`, (body) => {
    if (!isRecord(body)) throw new Error('Unexpected strategy response');
    return (body['model'] ?? null) as SavedModel | null;
  });
