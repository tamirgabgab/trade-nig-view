import { useSettingsStore } from '../store/settingsStore.ts';
import { useMediaQuery } from './useMediaQuery.ts';

/** Settings › Appearance › Motion (DEF3): Reduced or Full overrides the system's wish; Follow the
 *  system reads it. App puts the answer on the root as `data-reduced`, which the CSS reads. */
export function useReducedMotion(): boolean {
  const motion = useSettingsStore((s) => s.motion);
  const system = useMediaQuery('(prefers-reduced-motion: reduce)');
  return motion === 'reduced' || (motion === 'system' && system);
}
