import type { MarketData } from './dataSettings.ts';
import { useSettingsStore } from './settingsStore.ts';

/**
 * A plan's dollar-rate source (DEF5, ADR 0129): 'settings' while the plan was never edited (it
 * follows Settings › Market data), the source it took on its first edit after that, or null for
 * a plan saved before DEF5 (the backend's old source for its screen, so its numbers stay).
 */
export type FxChoice = MarketData['fx_source'] | 'settings' | null;

/** A stored choice; a plan stored without one is from before DEF5. */
export const readFxChoice = (v: unknown): FxChoice =>
  v === 'boi' || v === 'yahoo' || v === 'settings' ? v : null;

/** The source a plan uses now: Settings' for a plan never edited. */
export const fxNow = (choice: FxChoice): MarketData['fx_source'] | null =>
  choice === 'settings' ? useSettingsStore.getState().marketData.fx_source : choice;

/** The request's field: none for a plan from before DEF5 (so a saved request reads the same). */
export const fxField = (choice: FxChoice): { fx_source?: MarketData['fx_source'] } => {
  const fx = fxNow(choice);
  return fx === null ? {} : { fx_source: fx };
};
