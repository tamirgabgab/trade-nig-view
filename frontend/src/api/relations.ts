import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { apiGet, apiPost, checked, type Schemas } from './client.ts';
import { runJob, type JobWatch } from './jobs.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { savedNow } from '../store/settingsSync.ts';

/**
 * The relationships lab (QB5, ADR 0149), `/api/relations`: every read answers from the stored
 * run (a matrix over the research universe, its clusters and each stock's correlation break);
 * Recompute runs it again as a Planner job. Factor exposure of a stock, a strategy's equity and a
 * paper account.
 */

type RelationsLab = Schemas['RelationsOut'];
export type RelationsSummary = Schemas['RelationsSummary'];
export type BreakRow = Schemas['BreakRow'];
export type RelationsMap = Schemas['RelationsMap'];
export type RelationsSeries = Schemas['RelationsSeries'];
export type FactorExposure = Schemas['FactorExposure'];

const KEY = ['relations'];

const parseLab = (b: unknown) => checked(b, 'groups', 'relationships lab') as RelationsLab;
const parseSummary = (b: unknown) =>
  checked(b, 'clusters', 'relationships run') as RelationsSummary;
const parseMap = (b: unknown) => checked(b, 'nodes', 'relationships map') as RelationsMap;
const parseSeries = (b: unknown) => checked(b, 'rho', 'rolling correlation') as RelationsSeries;
const parseFactors = (b: unknown) => checked(b, 'rows', 'factor exposure') as FactorExposure;

/** The stored run, its stale flag and the run in progress (asked again while one runs). */
export function useRelations() {
  // Settings › Quant in the key: the stored run's stale flag is asked again when they change.
  const quant = useSettingsStore((s) => s.quant);
  return useQuery({
    queryKey: [...KEY, quant],
    queryFn: async ({ signal }) => {
      await savedNow(); // the backend reads its saved copy: send the change first
      return apiGet('/relations', parseLab, { signal });
    },
    networkMode: 'always', // the backend is on this computer: no internet is needed
    placeholderData: keepPreviousData,
  });
}

/** Recompute, or follow the run already going (the nightly one): progress and Cancel. */
export function runRelations(watch: JobWatch): Promise<RelationsSummary> {
  return runJob('/relations/run', {}, '/relations/jobs', parseSummary, watch);
}

/** A group's tree (the map), from the stored run. */
export function useRelationsMap(group: string | null, computedAt: string | undefined) {
  const nodes = useSettingsStore((s) => s.quant.map_nodes);
  return useQuery({
    queryKey: [...KEY, 'map', group, computedAt, nodes],
    queryFn: async ({ signal }) => {
      await savedNow();
      return apiGet(`/relations/map?group=${encodeURIComponent(group ?? '')}`, parseMap, {
        signal,
      });
    },
    enabled: group !== null && computedAt !== undefined,
    placeholderData: keepPreviousData,
  });
}

/** A stock's rolling correlation with its ETF and its range's lower bound, over the last year. */
export function useRelationsSeries(symbol: string | null, computedAt: string | undefined) {
  return useQuery({
    queryKey: [...KEY, 'series', symbol, computedAt],
    queryFn: ({ signal }) =>
      apiGet(`/relations/series?symbol=${encodeURIComponent(symbol ?? '')}`, parseSeries, {
        signal,
      }),
    enabled: symbol !== null && computedAt !== undefined,
  });
}

/** A stock's factor exposure over Settings › Quant's factor window. */
export function useStockFactors(symbol: string | null) {
  const window = useSettingsStore((s) => s.quant.factor_window);
  return useQuery({
    queryKey: [...KEY, 'factors', symbol, window],
    queryFn: async ({ signal }) => {
      await savedNow();
      return apiGet(`/relations/factors?symbol=${encodeURIComponent(symbol ?? '')}`, parseFactors, {
        signal,
      });
    },
    enabled: symbol !== null,
  });
}

/** A strategy's equity (a backtest's days and equity): its factor exposure. */
export function useEquityFactors(days: readonly number[], equity: readonly number[]) {
  return useQuery({
    queryKey: [...KEY, 'equity', days.length, days.at(0), days.at(-1), equity.at(-1)],
    queryFn: ({ signal }) =>
      apiPost('/factors', { days, equity, subject: 'this strategy' }, parseFactors, { signal }),
    enabled: days.length > 1 && days.length === equity.length,
  });
}

/** A paper account's factor exposure (its equity in dollars). */
export function useAccountFactors(account: string) {
  return useQuery({
    queryKey: [...KEY, 'account', account],
    queryFn: ({ signal }) =>
      apiGet(`/accounts/${encodeURIComponent(account)}/factors`, parseFactors, { signal }),
  });
}
