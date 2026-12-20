import { useQuery } from '@tanstack/react-query';
import { useShallow } from 'zustand/react/shallow';

import { taxPresets } from '../api/planner.ts';
import { homesOf, resolveTaxes, usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import { perSlot, SLOTS, type Slot } from '../store/plannerStore.ts';
import type { HomeTaxes } from './compare.ts';

/**
 * The built-in tax tables, the two the apartment on screen stands for (`taxes`) and those of
 * every option (`all`). Each is null until the built-in ones arrive, so a plan is never run
 * with a missing table read as "no tax".
 */
export function useHomeTaxes() {
  const home = usePlannerHomeStore((s) => s.home);
  const homes = usePlannerHomeStore(useShallow(homesOf));
  const saved = usePlannerHomeStore((s) => s.saved);
  const presets = useQuery({
    queryKey: ['planner', 'tax-presets'],
    queryFn: taxPresets,
    staleTime: Infinity,
  });
  const taxes = resolveTaxes(home, saved, presets.data);
  const each = perSlot((slot) => resolveTaxes(homes[slot], saved, presets.data));
  return {
    presets: presets.data,
    failed: presets.isError,
    taxes,
    all: SLOTS.some((slot) => each[slot] === null) ? null : (each as Record<Slot, HomeTaxes>),
  };
}
