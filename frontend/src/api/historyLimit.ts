import { STORAGE_DEFAULTS } from '../store/dataSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';

/**
 * A strategy run's body with Settings › Storage › Bars a strategy run reads (DEF5, ADR 0129).
 * Added when the request is sent, not to its query key, and only when it is not the default,
 * so a saved run's request reads as it did.
 */
export function withHistory<T extends object>(body: T): T | (T & { history_limit: number }) {
  const bars = useSettingsStore.getState().storage.history_bars;
  return bars === STORAGE_DEFAULTS.history_bars ? body : { ...body, history_limit: bars };
}

/** The query key's part of the limit: none at the default, so a saved run's key stays as it was;
 *  another limit runs again rather than show a cached run of the old one. */
export function historyKey(): number[] {
  const bars = useSettingsStore.getState().storage.history_bars;
  return bars === STORAGE_DEFAULTS.history_bars ? [] : [bars];
}

/** Subscribes a run's hook to the limit, so its key follows it. */
export const useHistoryBars = (): number => useSettingsStore((s) => s.storage.history_bars);
