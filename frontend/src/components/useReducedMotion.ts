import { useSettingsStore, type InterfaceLook } from '../store/settingsStore.ts';
import { useMediaQuery } from './useMediaQuery.ts';

const QUERY = '(prefers-reduced-motion: reduce)';

const reduced = (motion: InterfaceLook['motion'], system: boolean) =>
  motion === 'reduced' || (motion === 'system' && system);

/** Settings › Appearance › Motion (DEF3): Reduced or Full overrides the system's wish; Follow the
 *  system reads it. App puts the answer on the root as `data-reduced`, which the CSS reads. */
export function useReducedMotion(): boolean {
  return reduced(
    useSettingsStore((s) => s.motion),
    useMediaQuery(QUERY),
  );
}

/** The same, read once (outside React). */
export function reducedNow(): boolean {
  const system = typeof window.matchMedia === 'function' && window.matchMedia(QUERY).matches;
  return reduced(useSettingsStore.getState().motion, system);
}
