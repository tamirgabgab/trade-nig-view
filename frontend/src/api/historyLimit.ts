import { STORAGE_DEFAULTS } from '../store/dataSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';

/**
 * A strategy run's body with Settings › Storage › Bars a strategy run reads (DEF5, ADR 0128).
 * Added when the request is sent, not to its query key, and only when it is not the default,
 * so a saved run's request reads as it did.
 */
export function withHistory<T extends object>(body: T): T | (T & { history_limit: number }) {
  const bars = useSettingsStore.getState().storage.history_bars;
  return bars === STORAGE_DEFAULTS.history_bars ? body : { ...body, history_limit: bars };
}
