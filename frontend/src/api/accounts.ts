import { useQueries, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';

import { chime, notifyHidden } from '../store/notify.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';
import { PROFILE_IDS, type ProfileId } from './strategies.ts';

/**
 * The live paper accounts (AG2, ADR 0090), `/api/accounts`: one a profile, in shekels, run by the
 * backend's `AgentService` on the real clock. Paper only: nothing here sends an order anywhere.
 */

export type Account = Schemas['PaperAccountOut'];
export type AccountView = Schemas['PaperAccountView'];
export type Note = Schemas['Note'];
export type StoredBoard = Schemas['StoredBoard'];
export type Control = 'pause' | 'resume';
export type Side = Account['side'];
export type Limits = Schemas['Limits'];
export type Risk = Schemas['RiskOut'];
export type PortfolioIn = Schemas['PortfolioIn'];
export type TrendAccountIn = Schemas['TrendAccountIn'];
export type TrendNow = Schemas['TrendNow'];

/** A response checked for a key it must have (the caller reads it as the schema's type). */
function need(body: unknown, key: string, what: string): object {
  if (!isRecord(body) || !(key in body)) throw new Error(`Unexpected ${what} response`);
  return body;
}

const account = (body: unknown) => need(body, 'id', 'account') as Account;

const ACCOUNTS_KEY = ['accounts'];
/** The service's own step (Settings › Agents, DEF7). */
const pollMs = () => useSettingsStore.getState().agents.poll_s * 1000;

export const useAccounts = () =>
  useQuery({
    queryKey: ACCOUNTS_KEY,
    queryFn: () =>
      apiGet('/accounts', (b) => {
        if (!Array.isArray(b)) throw new Error('Unexpected accounts response');
        return b as Account[];
      }),
    refetchInterval: pollMs,
  });

const path = (id: string) => `/accounts/${encodeURIComponent(id)}`;

export type PaperFill = Schemas['PaperFill'];

/** Every paper account's entries and exits of `symbol`, for the chart's markers (LP2). */
export const usePaperFills = (symbol: string, enabled: boolean) =>
  useQuery({
    queryKey: [...ACCOUNTS_KEY, 'fills', symbol],
    queryFn: () =>
      apiGet(`/accounts/fills?symbol=${encodeURIComponent(symbol)}`, (b) => {
        if (!Array.isArray(b)) throw new Error('Unexpected fills response');
        return b as PaperFill[];
      }),
    enabled,
    refetchInterval: pollMs,
  });

const viewQuery = (id: string | null) => ({
  queryKey: [...ACCOUNTS_KEY, id],
  queryFn: () => apiGet(path(id ?? ''), (b) => need(b, 'curve', 'account') as AccountView),
  enabled: id !== null,
  refetchInterval: pollMs,
});

export const useAccountView = (id: string | null) => useQuery(viewQuery(id));

/** Several accounts' views, each shown as it comes (Agents › Home, BT5). */
export const useAccountViews = (ids: readonly string[]) =>
  useQueries({ queries: ids.map(viewQuery) });

export type Lifecycle = Schemas['Lifecycle'];
export type Bot = Schemas['Bot'];
export type Fall = Schemas['Fall'];

/** Every bot by its stage, and the failure log (BT4, ADR 0266): read again at each visit, since a
 *  board's run and a proposal change it too, and as often as the accounts, which may stop. */
export const useLifecycle = () =>
  useQuery({
    queryKey: [...ACCOUNTS_KEY, 'lifecycle'],
    queryFn: () => apiGet('/lifecycle', (b) => need(b, 'bots', 'lifecycle') as Lifecycle),
    refetchOnMount: 'always',
    refetchInterval: pollMs,
  });

const modelsQuery = (profile: ProfileId) => ({
  queryKey: [...ACCOUNTS_KEY, 'models', profile],
  queryFn: () =>
    apiGet(`/accounts/models/${encodeURIComponent(profile)}`, (b) => {
      if (!Array.isArray(b)) throw new Error('Unexpected models response');
      return b as Schemas['AccountModel'][];
    }),
});

/** The profile's saved models with their side, newest first: an account's choice. */
export const useAccountModels = (profile: ProfileId) => useQuery(modelsQuery(profile));

/** Every profile's saved models, each with its profile: a portfolio's choice (AG4). */
export const usePortfolioModels = () =>
  useQueries({
    queries: PROFILE_IDS.map(modelsQuery),
    combine: (results) =>
      PROFILE_IDS.flatMap((profile, i) => (results[i]?.data ?? []).map((m) => ({ ...m, profile }))),
  });

/** The profile's board as the service last made it; null: not yet. */
export const useStoredBoard = (profile: ProfileId) =>
  useQuery({
    queryKey: [...ACCOUNTS_KEY, 'board', profile],
    queryFn: () =>
      apiGet(`/accounts/boards/${encodeURIComponent(profile)}`, (b) =>
        b === null ? null : (need(b, 'board', 'board') as StoredBoard),
      ),
    refetchInterval: pollMs,
  });

/** Start (a profile's account, a portfolio or a trend portfolio's row, BT4), pause, resume, add
 *  the stop rule, retire, Update now; every account query reloads after each. */
export function useAccountActions() {
  const client = useQueryClient();
  const after = <T>(request: Promise<T>) =>
    request.finally(() => void client.invalidateQueries({ queryKey: ACCOUNTS_KEY }));
  return {
    start: (body: Schemas['PaperAccountIn']) => after(apiPost('/accounts', body, account)),
    startPortfolio: (body: PortfolioIn) => after(apiPost('/accounts/portfolio', body, account)),
    startTrend: (body: TrendAccountIn) => after(apiPost('/accounts/trend', body, account)),
    control: (id: string, kind: Control) => after(apiPost(`${path(id)}/${kind}`, {}, account)),
    addRule: (id: string) => after(apiPost(`${path(id)}/rule`, {}, account)),
    retire: (id: string, reason: string) =>
      after(apiPost(`${path(id)}/retire`, { reason }, account)).finally(
        // Its row on the board says that the rule fell before (BT4).
        () => void client.invalidateQueries({ queryKey: ['leaderboard'] }),
      ),
    update: () =>
      after(
        apiPost('/accounts/update', {}, (b) => need(b, 'accounts', 'update') as Schemas['StepOut']),
      ),
  };
}

const SEEN = 'chartlab.accountNotes.seen';

function readSeen(): number | null {
  try {
    const stored = localStorage.getItem(SEEN);
    const value = Number(stored);
    // 0 is a visit that saw no note yet: the notes made since show.
    return stored !== null && Number.isInteger(value) && value >= 0 ? value : null;
  } catch {
    return null;
  }
}

function writeSeen(seq: number): void {
  try {
    localStorage.setItem(SEEN, String(seq));
  } catch {
    // Private mode: the notes since the page opened only.
  }
}

/** Each new note (an account's orders and fills, a board's change, the summary of a long
 *  absence): a toast, and a browser notification while the page is hidden. The last one shown is
 *  remembered once its toast or notification is on screen, so the notes made while the page was
 *  closed, or not shown, show when it opens. */
export function useAccountNotes(): void {
  const seen = useRef<number | null>(null);
  const notes = useQuery({
    queryKey: ['account-notes'],
    queryFn: () =>
      apiGet(
        `/accounts/notes?since=${String(seen.current ?? readSeen() ?? 0)}`,
        (b) => need(b, 'log', 'notes') as Schemas['Notes'],
      ),
    refetchInterval: pollMs,
    refetchIntervalInBackground: true, // a hidden window rings and notifies too (FL1)
  });
  const data = notes.data;
  useEffect(() => {
    if (data === undefined) return;
    const last = seen.current ?? readSeen();
    seen.current = data.seq;
    const shown = () => {
      writeSeen(data.seq);
    };
    if (last === null || data.seq <= last) {
      shown(); // a first visit starts here
      return;
    }
    const fresh = (data.log ?? []).filter((n) => n.seq > last);
    const newest = fresh.at(-1);
    if (newest === undefined) {
      shown();
      return;
    }
    const more = fresh.length > 1 ? ` (and ${String(fresh.length - 1)} more)` : '';
    useUiStore.getState().showToast(`${newest.title}: ${newest.body}${more}`, undefined, shown);
    // New recommendations have their own sound and switch; the accounts' notes have no sound.
    const board = fresh.findLast((n) => n.kind === 'board');
    if (board !== undefined) chime('board', board.seq);
    const told = fresh.map((n) =>
      notifyHidden(
        n.kind === 'board' ? 'board' : 'accounts',
        `ChartLab: ${n.title}`,
        n.body,
        `chartlab-note-${String(n.seq)}`,
      ),
    );
    void Promise.all(told).then((t) => {
      if (t.some(Boolean)) shown();
    });
  }, [data]);
}
