import { useEffect, useRef, useState, type RefObject } from 'react';

import { useUiStore, type RowGo } from '../store/uiStore.ts';

/**
 * A chart marker's row (LP2): the click's `rowGo`, taken once when `pick` matches it (then
 * cleared, so a panel mounted later does not take it again), and the `[data-focused]` element
 * inside `box` scrolled into view once per click, as soon as it is there.
 */
export function useRowFocus<T extends string | number>(
  pick: (go: RowGo) => T | null,
  { box, onTake }: { box?: RefObject<HTMLElement | null>; onTake?: (value: T) => void } = {},
): T | null {
  const go = useUiStore((s) => s.rowGo);
  const [focus, setFocus] = useState<{ value: T; seq: number } | null>(null);
  const picked = go === null ? null : pick(go);
  if (go !== null && picked !== null && go.seq !== focus?.seq) {
    setFocus({ value: picked, seq: go.seq });
    onTake?.(picked);
  }
  useEffect(() => {
    if (picked !== null) useUiStore.setState({ rowGo: null });
  }, [picked, go]);
  const scrolled = useRef(0);
  useEffect(() => {
    if (focus === null || scrolled.current === focus.seq) return;
    const row = box?.current?.querySelector('[data-focused]');
    if (row) {
      row.scrollIntoView({ block: 'nearest' });
      scrolled.current = focus.seq;
    }
  });
  return focus?.value ?? null;
}
