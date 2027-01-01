import { onlineManager, type Query, type QueryClient } from '@tanstack/react-query';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { ApiError } from '../api/client.ts';
import { aroundToday } from '../calendar/events.ts';
import { addDays } from '../components/calendar.ts';
import { localToday } from '../components/lessonsView.ts';
import { EVENT_DAYS } from '../components/useSymbolEvents.ts';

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
  /** The question's place: one answer a question, whatever day or bar it was asked on. */
  place: string;
  /** The question itself (`questionOf`). */
  question: string;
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
      request.result.createObjectStore('answers', { keyPath: 'place' });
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

/** A query's question as text, without the day it is asked on: tomorrow it is the same one. The
 *  calendar is asked for the months around today, for three months from it (a symbol's events, by
 *  its exchange's day) and until the end of the year after next (a chart's marks). */
function questionOf({ queryHash }: Query): string {
  const day = localToday();
  const { start, end } = aroundToday(day);
  const text = queryHash.replaceAll(new Date().toDateString(), 'today');
  if (!text.startsWith('["calendar"')) return text;
  return text
    .replace(`start=${start}&end=${end}`, 'around today')
    .replace(/start=([-\d]+)&end=([-\d]+)/, (range, from: string, until: string) =>
      until === addDays(from, EVENT_DAYS) ? 'from today' : range,
    )
    .replace(`end=${String(Number(day.slice(0, 4)) + 2)}-12-31`, 'for two years');
}

/** An indicator is asked again at each new bar: its newest answer takes the last one's place. */
const placeOf = (question: string) =>
  question.startsWith('["indicator"') ? question.replace(/"(start|end)":[^,}]+/g, '') : question;

const noop = () => undefined;

/** Neither too old nor another build's. */
const isGood = ({ at, build }: Answer) => Date.now() - at < KEPT_MS && build === script();

/** Keeps an answer, when there is one. */
function keep(query: Query): void {
  const { data, dataUpdatedAt: at } = query.state;
  if (data === undefined || query.queryKey[0] === 'health') return;
  const question = questionOf(query);
  const answer: Answer = { place: placeOf(question), question, data, at, build: script() };
  // What the browser cannot hold (no room, a value that is no data) is not kept.
  answers('readwrite')
    .then((s) => done(s.put(answer)))
    .catch(() => {
      unkept = true;
    });
}
/** An answer of this opening that the browser did not take. */
let unkept = false;

/** Nothing that was read is missing from what is kept: no answer refused by the browser, none the
 *  server failed to give (what it refuses it will refuse again). */
export const isAllKept = (client: QueryClient): boolean =>
  !unkept &&
  client
    .getQueryCache()
    .getAll()
    .every(
      ({ state: { error } }) => error === null || (error instanceof ApiError && error.status < 500),
    );

async function dropOld(): Promise<void> {
  const store = await answers('readwrite');
  for (const answer of (await done(store.getAll())) as Answer[])
    if (!isGood(answer)) store.delete(answer.place);
}

/** What was read until now is kept, and from here on each answer as it comes. What is too old is
 *  deleted, at each opening. */
export function keepAnswers(client: QueryClient): () => void {
  dropOld().catch(noop);
  const cache = client.getQueryCache();
  cache.getAll().forEach(keep);
  return cache.subscribe((event) => {
    if (event.type === 'updated' && event.action.type === 'success') keep(event.query as Query);
  });
}

/**
 * The computer does not answer: until the returned function is called nothing more is asked of it,
 * and what a page shows, or comes to show, is filled from what was kept.
 */
export function showKept(client: QueryClient): () => void {
  const cache = client.getQueryCache();
  const fill = async (query: Query) => {
    const { data, dataUpdatedAt, status } = query.state;
    if (data !== undefined) {
      // What is here stays, without the error of asking again in vain.
      if (status === 'error')
        client.setQueryData(query.queryKey, data, { updatedAt: dataUpdatedAt });
      return;
    }
    const question = questionOf(query);
    const answer = (await done((await answers('readonly')).get(placeOf(question)))) as
      Answer | undefined;
    if (answer?.question === question && isGood(answer) && query.state.data === undefined)
      client.setQueryData(query.queryKey, answer.data, { updatedAt: answer.at });
  };
  const show = (query: Query) => {
    if (query.queryKey[0] !== 'health') fill(query).catch(noop); // no store: the page's own words
  };
  onlineManager.setOnline(false);
  // One that waits for another answer before it asks (not active yet) too.
  cache
    .getAll()
    .filter((query) => query.getObserversCount() > 0)
    .forEach(show);
  // What was on its way goes on: one slow answer to "are you there" ends no reading. When it fails
  // it is filled as the rest.
  const stop = cache.subscribe((event) => {
    const failed = event.type === 'updated' && event.action.type === 'error';
    if (failed || event.type === 'observerAdded') show(event.query as Query);
  });
  return () => {
    stop();
    onlineManager.setOnline(true);
    void client.invalidateQueries({}, { cancelRefetch: false });
  };
}

/** When all of it was last read ahead, by which build: one reading an hour, over its openings too. */
const READ = 'chartlab.phoneRead';
export const AGAIN_MS = 3_600_000;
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

/** The oldest answer on the screen (ms), and whether something there was not kept. */
export function onScreen(client: QueryClient): { at: number | null; missing: boolean } {
  const shown = client
    .getQueryCache()
    .findAll({ type: 'active' })
    // Lists that do not change with the time (the symbols' names) say nothing of a number's age.
    .filter((q) => q.observers.some((o) => o.options.staleTime !== Infinity))
    .filter((q) => q.queryKey[0] !== 'health');
  const times = shown.map((q) => q.state.dataUpdatedAt).filter((at) => at > 0);
  return {
    at: times.length === 0 ? null : Math.min(...times),
    // The server's own refusal is its answer.
    missing: shown.some(
      ({ state }) => state.data === undefined && !(state.error instanceof ApiError),
    ),
  };
}

/** The page and the files it loaded, for `phone-sw.js`: the files first, then the page that names
 *  them, then what an older build left. It throws when it could not. */
export async function keepShell(): Promise<void> {
  const page = await fetch('/');
  // Of a newer build than this one: its own opening keeps it, with its files.
  if (!page.ok || !(await page.clone().text()).includes(script())) throw new Error('Another build');
  const files = new Set(
    performance
      .getEntriesByType('resource')
      .map((e) => new URL(e.name))
      .filter((u) => u.origin === window.location.origin && u.pathname.startsWith('/assets/'))
      .map((u) => u.pathname),
  );
  if (!files.has(script())) throw new Error('The list of files is not whole');
  const shell = await caches.open(SHELL);
  for (const file of files) if ((await shell.match(file)) === undefined) await shell.add(file);
  await shell.put('/', page);
  for (const { url } of await shell.keys()) {
    const { pathname } = new URL(url);
    if (pathname !== '/' && !files.has(pathname)) await shell.delete(url);
  }
}
