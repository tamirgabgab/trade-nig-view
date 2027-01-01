import type { Query, QueryClient } from '@tanstack/react-query';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

/**
 * What the phone read, kept on it for when the computer is off (PH4, ADR 0323; the user's choice:
 * everything, amounts too, for seven days). Each answer is kept with its own time, as the app holds
 * it, and only answers the phone's door gives reach here. Deleted: one older than seven days, all
 * of them with the switch, and all of them by the page a disconnected phone gets
 * (`backend/app/phone/page/pair.js`, which knows both names below).
 */
export const KEPT_MS = 7 * 86_400_000;
const ANSWERS = 'chartlab-kept';
const SHELL = 'chartlab-shell';

interface Answer {
  hash: string;
  key: readonly unknown[];
  data: unknown;
  /** When the computer gave it (ms). */
  at: number;
  /** The app's build that read it: another one may hold the same answer in another form. */
  build: string;
}

/** The switch in More; on at first. The phone's own. */
export const useKeeping = create<{ on: boolean }>()(
  persist((): { on: boolean } => ({ on: true }), {
    name: 'chartlab.phoneKeeping',
    storage: createJSONStorage(() => localStorage),
  }),
);

const script = () =>
  document.querySelector('script[type="module"][src]')?.getAttribute('src') ?? 'development';

const done = <T>(request: IDBRequest<T>) =>
  new Promise<T>((resolve, reject) => {
    request.onsuccess = () => {
      resolve(request.result);
    };
    request.onerror = () => {
      reject(request.error ?? new Error('IndexedDB'));
    };
  });

let opened: Promise<IDBDatabase> | undefined;
async function answers(mode: IDBTransactionMode): Promise<IDBObjectStore> {
  if (opened === undefined) {
    const request = indexedDB.open(ANSWERS, 1);
    request.onupgradeneeded = () => {
      request.result.createObjectStore('answers', { keyPath: 'hash' });
    };
    opened = done(request);
    void opened.then((db) => {
      db.onversionchange = () => {
        db.close(); // it is being deleted
      };
    });
  }
  return (await opened).transaction('answers', mode).objectStore('answers');
}

/** The answers this build may show; one too old, or another build's, is deleted. */
async function readKept(now = Date.now()): Promise<Answer[]> {
  const store = await answers('readwrite');
  const all = (await done(store.getAll())) as Answer[];
  const good = ({ at, build }: Answer) => now - at < KEPT_MS && build === script();
  for (const old of all) if (!good(old)) store.delete(old.hash);
  return all.filter(good);
}

const noop = () => undefined;

/** Keeps an answer, when there is one. */
function keep({ queryHash: hash, queryKey, state }: Query): void {
  if (state.data === undefined || queryKey[0] === 'health') return;
  const answer: Answer = {
    hash,
    key: queryKey,
    data: state.data,
    at: state.dataUpdatedAt,
    build: script(),
  };
  // What the browser cannot hold (no room, a value that is no data) is not kept.
  answers('readwrite')
    .then((s) => done(s.put(answer)))
    .catch(noop);
}

/** What was read until now is kept, and from here on each answer as it comes. */
export function keepAnswers(client: QueryClient): () => void {
  readKept().catch(noop); // each opening deletes what is too old
  const cache = client.getQueryCache();
  cache.getAll().forEach(keep);
  return cache.subscribe((event) => {
    if (event.type === 'updated' && event.action.type === 'success') keep(event.query as Query);
  });
}

/** The computer does not answer: what was kept goes back where nothing newer is. */
export async function putBack(client: QueryClient): Promise<void> {
  for (const { key, data, at } of await readKept())
    if ((client.getQueryState(key)?.dataUpdatedAt ?? 0) < at)
      client.setQueryData(key, data, { updatedAt: at });
}

/** When all of it was last read ahead, by which build: one reading an hour, over its openings too. */
const READ = 'chartlab.phoneRead';
const AGAIN_MS = 3_600_000;
export const isRead = (): boolean => {
  const [at, build] = (localStorage.getItem(READ) ?? '').split(' ');
  return build === script() && Date.now() - Number(at) < AGAIN_MS;
};
export const markRead = (): void => {
  localStorage.setItem(READ, `${String(Date.now())} ${script()}`);
};

/** Nothing that was read stays. */
export async function forget(): Promise<void> {
  localStorage.removeItem(READ);
  await done((await answers('readwrite')).clear());
}

/** What the app asks for around its pages (the window's title, the palette), and two reminders asked
 *  by the day: nothing on the screen misses them. */
const AROUND: readonly unknown[] = ['health', 'quotes', 'backtest-runs', 'advance-due', 'reviews'];

/** The oldest answer on the screen (ms), and whether something there was not kept. */
export function onScreen(client: QueryClient): { at: number | null; missing: boolean } {
  const shown = client
    .getQueryCache()
    .findAll({ type: 'active' })
    // Lists that do not change with the time (the symbols' names) say nothing of a number's age.
    .filter((q) => q.observers.some((o) => o.options.staleTime !== Infinity))
    .filter((q) => !q.queryKey.slice(0, 2).some((name) => AROUND.includes(name)));
  const times = shown.map((q) => q.state.dataUpdatedAt).filter((at) => at > 0);
  return {
    at: times.length === 0 ? null : Math.min(...times),
    missing: shown.some((q) => q.state.status === 'pending'),
  };
}

/** The page and the files it loaded, for `phone-sw.js`: the files first, then the page that names
 *  them, then what an older build left. */
export async function keepShell(): Promise<void> {
  const page = await fetch('/');
  // A newer build than this one: its own opening keeps it, with its files.
  if (!page.ok || !(await page.clone().text()).includes(script())) return;
  const files = new Set(
    performance
      .getEntriesByType('resource')
      .map((e) => new URL(e.name))
      .filter((u) => u.origin === window.location.origin && u.pathname.startsWith('/assets/'))
      .map((u) => u.pathname),
  );
  const shell = await caches.open(SHELL);
  for (const file of files) if ((await shell.match(file)) === undefined) await shell.add(file);
  await shell.put('/', page);
  for (const { url } of await shell.keys()) {
    const { pathname } = new URL(url);
    if (pathname !== '/' && !files.has(pathname)) await shell.delete(url);
  }
}
