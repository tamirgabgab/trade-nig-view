import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

/**
 * How the window that follows does it (DH7, ADR 0297). The main window's symbol always, until a
 * symbol is picked here; its interval and its crosshair when asked. Whether it follows is this
 * window's (a reload keeps it, a new window follows); the two choices are kept for the next one.
 */
interface FollowState {
  on: boolean;
  interval: boolean;
  crosshair: boolean;
  /** The symbol that waits for a replay, a drawing or a dialog here to end. */
  waiting: string | null;
  /** The main window's interval as last heard: only another one is a change. */
  heard: string | null;
}

const PAUSED = 'chartlab.follow.paused';

export const useFollowStore = create<FollowState>()(
  persist(
    (): FollowState => ({
      on: sessionStorage.getItem(PAUSED) === null,
      interval: false,
      crosshair: false,
      waiting: null,
      heard: null,
    }),
    {
      name: 'chartlab.follow',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: ({ interval, crosshair, heard }) => ({ interval, crosshair, heard }),
      merge: (persisted, current) => {
        const p = (persisted ?? {}) as Partial<FollowState>;
        return {
          ...current,
          interval: p.interval === true,
          crosshair: p.crosshair === true,
          heard: typeof p.heard === 'string' ? p.heard : null,
        };
      },
    },
  ),
);

export function setFollowing(on: boolean): void {
  if (on) sessionStorage.removeItem(PAUSED);
  else sessionStorage.setItem(PAUSED, '1');
  useFollowStore.setState({ on });
}
