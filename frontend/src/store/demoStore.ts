import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';

/** Which steps the window lists: those only the user can check first (the user's answer). */
export const SHOWN = ['manual', 'interface', 'video', 'demo_day', 'all'] as const;
export type Shown = (typeof SHOWN)[number];

interface DemoWindow {
  open: boolean;
  small: boolean;
  /** Its corner in px, as dragged; CSS keeps it in the window (the default: the right edge). */
  left: number;
  top: number;
  shown: Shown;
  hideMarked: boolean;
}

export const DEMO_DEFAULTS: DemoWindow = {
  open: false,
  small: false,
  left: 99_999,
  top: 64,
  shown: 'manual',
  hideMarked: false,
};

function sanitize(persisted: unknown): DemoWindow {
  const r = isRecord(persisted) ? persisted : {};
  const px = (key: 'left' | 'top') => {
    const v = r[key];
    return typeof v === 'number' && Number.isFinite(v) && v >= 0 ? v : DEMO_DEFAULTS[key];
  };
  return {
    open: r['open'] === true,
    small: r['small'] === true,
    left: px('left'),
    top: px('top'),
    shown: SHOWN.find((s) => s === r['shown']) ?? DEMO_DEFAULTS.shown,
    hideMarked: r['hideMarked'] === true,
  };
}

/** The demo centre's window (DC1): it stays as it was left, over every view and after a reload. */
export const useDemoStore = create<DemoWindow>()(
  persist(() => DEMO_DEFAULTS, {
    name: 'chartlab.demo',
    version: 1,
    storage: createJSONStorage(() => localStorage),
    merge: (persisted) => sanitize(persisted),
  }),
);

/** Open the window in full, or close the one that is. */
export const toggleDemo = (): void => {
  useDemoStore.setState((s) =>
    s.open && !s.small ? { open: false } : { open: true, small: false },
  );
};
