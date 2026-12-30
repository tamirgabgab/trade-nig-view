import { create } from 'zustand';

/** How many `ModalShell`s are open, a page's own too: a symbol sent from another window waits for
 *  them (`chartBusy`, DH9). */
export const useOpenDialogs = create<{ count: number }>()(() => ({ count: 0 }));

/** One more is open; returns its close. */
export function dialogOpened(): () => void {
  const add = (by: number) => {
    useOpenDialogs.setState(({ count }) => ({ count: count + by }));
  };
  add(1);
  return () => {
    add(-1);
  };
}
