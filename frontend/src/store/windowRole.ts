import { createJSONStorage, type StateStorage } from 'zustand/middleware';

/**
 * What this window is (DH7, ADR 0297), read once from its address, which a reload keeps: the app as
 * it is opened, a page opened beside it, or the chart that follows it.
 */
export type WindowRole = 'main' | 'page' | 'follow';

export function roleOf(search: string): WindowRole {
  const role = new URLSearchParams(search).get('window');
  return role === 'page' || role === 'follow' ? role : 'main';
}

/** The main one outside a browser too: the e2e tests read the stores in Node. */
export const windowRole: WindowRole =
  typeof window === 'undefined' ? 'main' : roleOf(window.location.search);

/** The address of a window of that role on `hash`. */
export const windowAddress = (role: Exclude<WindowRole, 'main'>, hash: string) =>
  `/?window=${role}${hash}`;

/**
 * The window that follows keeps a look of its own: the keys of the chart's stores have a copy for
 * it. With `first`, it starts from the main window's.
 */
export function followerStorage({ first }: { first: boolean }): StateStorage {
  const own = (key: string) => `${key}.follow`;
  return {
    getItem: (key) => localStorage.getItem(own(key)) ?? (first ? localStorage.getItem(key) : null),
    setItem: (key, value) => {
      localStorage.setItem(own(key), value);
    },
    removeItem: (key) => {
      localStorage.removeItem(own(key));
    },
  };
}

/** The storage of what each chart window has of its own. */
export const chartStorage = (from: { first: boolean } = { first: true }) =>
  createJSONStorage(() => (windowRole === 'follow' ? followerStorage(from) : localStorage));
