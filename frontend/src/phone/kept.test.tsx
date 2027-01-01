import { onlineManager, QueryClient, QueryObserver } from '@tanstack/react-query';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { apiGet, ServerDownError } from '../api/client.ts';
import type { LedgerAccount } from '../api/ledger.ts';
import { aroundToday } from '../calendar/events.ts';
import { addDays } from '../components/calendar.ts';
import { phoneCards } from '../today/cards.ts';
import { TODAY_CARDS } from '../store/generalSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { Away } from './Away.tsx';
import { isAllKept, keepAnswers, onScreen, showKept } from './kept.ts';
import { PhoneTransactions } from './PhoneTransactions.tsx';

const ACCOUNTS = [
  { id: 1, name: 'Broker' },
  { id: 2, name: 'Bank' },
] as unknown as LedgerAccount[];
const trade = (id: number, day: string, more: object) => ({
  id,
  account_id: 1,
  day,
  kind: 'buy',
  currency: 'USD',
  symbol: 'AAA',
  units: 2,
  price: 10,
  amount: 20,
  fee: 0,
  tax: 0,
  ratio: null,
  to_currency: null,
  to_amount: null,
  note: '',
  ...more,
});

/** As much of IndexedDB as `kept.ts` uses, which jsdom has none of. */
function fakeStore() {
  const rows = new Map<string, { place: string }>();
  const request = (result: unknown) => {
    const made = { result, onsuccess: null as null | (() => void) };
    setTimeout(() => made.onsuccess?.());
    return made;
  };
  const store = {
    put: (row: { place: string }) => request(rows.set(row.place, structuredClone(row))),
    get: (place: string) => request(rows.get(place)),
    getAll: () => request([...rows.values()]),
    delete: (place: string) => request(rows.delete(place)),
    clear: () => {
      rows.clear();
      return request(undefined);
    },
  };
  return { open: () => request({ transaction: () => ({ objectStore: () => store }) }) };
}

beforeEach(() => {
  localStorage.setItem('chartlab.phone', '1');
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('the phone’s transactions (PH4)', () => {
  it('are two lines each, a year at a time, and open the page of their day', async () => {
    vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-11-20T12:00:00Z') });
    stubApi({
      '/api/ledger/transactions': () =>
        jsonResponse([
          trade(4, '2026-12-01', { kind: 'sell' }),
          trade(3, '2026-03-04', { kind: 'sell', fee: 3, tax: 1.5, note: 'why' }),
          trade(2, '2025-02-03', { account_id: 2, symbol: 'BBB' }),
        ]),
    });
    renderWithQuery(<PhoneTransactions account={null} accounts={ACCOUNTS} />);
    expect(await screen.findByText(/^2026 · 2 transactions/)).toBeVisible();
    expect(screen.getByText(/^2025 · 1 transaction$/)).toBeVisible();
    const [ahead, sold] = screen.getAllByRole('button');
    expect(ahead).toBeDisabled(); // typed ahead: its day has no page yet
    expect(sold).toHaveTextContent(
      'Sell AAA$20.0004/03/2026 · 2 × $10.00 · commission $3.00 · tax $1.50 · Broker · why',
    );
    await userEvent.click(sold as HTMLElement);
    expect(useUiStore.getState()).toMatchObject({ view: 'day', pageTabs: { day: '2026-03-04' } });
  });

  it('are of the account chosen', async () => {
    stubApi({
      '/api/ledger/transactions': () =>
        jsonResponse([trade(1, '2025-02-03', {}), trade(2, '2025-02-03', { account_id: 2 })]),
    });
    renderWithQuery(<PhoneTransactions account={2} accounts={ACCOUNTS} />);
    expect(await screen.findByText(/^2025 · 1 transaction$/)).toBeVisible();
  });
});

it('Today on the phone: what was, then what is ahead, each in the order chosen', () => {
  expect(phoneCards(TODAY_CARDS)).toEqual([
    'portfolio',
    'fired',
    'movers',
    'upcoming',
    'goals',
    'calendar',
  ]);
});

describe('the phone without its computer (PH4)', () => {
  it('says the time of the oldest answer on the screen, and that something was not kept', () => {
    const client = new QueryClient();
    const open = (key: string, staleTime: number, updatedAt?: number) => {
      if (updatedAt !== undefined) client.setQueryData([key], 1, { updatedAt });
      return new QueryObserver(client, {
        queryKey: [key],
        queryFn: () => new Promise<number>(() => undefined),
        staleTime,
      }).subscribe(() => undefined);
    };
    expect(onScreen(client)).toEqual({ at: null, missing: false });
    client.setQueryData(['a page left'], 1, { updatedAt: 1 });
    const stops = [
      open('names', Infinity, 2), // not a number with an age
      open('value', 0, 5000),
      open('chart', 0, 7000),
    ];
    expect(onScreen(client)).toEqual({ at: 5000, missing: false });
    stops.push(open('never read', 0));
    expect(onScreen(client)).toEqual({ at: 5000, missing: true });
    stops.forEach((stop) => {
      stop();
    });
  });

  describe('with what was kept', () => {
    const DAY = 86_400_000;
    const MONDAY = Date.parse('2026-11-30T20:00:00Z');
    /** What the phone asked and got; null: the computer is off. */
    let answer: ((of: string) => unknown) | null;
    const read = (client: QueryClient, key: readonly unknown[], name: string) =>
      new QueryObserver(client, {
        queryKey: key,
        queryFn: () =>
          answer === null
            ? Promise.reject(new ServerDownError())
            : Promise.resolve(answer(name) as string),
        retry: false,
      });
    const settle = () => new Promise((resolve) => setTimeout(resolve, 20));

    beforeEach(() => {
      vi.useFakeTimers({ toFake: ['Date'], now: MONDAY });
      vi.stubGlobal('indexedDB', fakeStore());
      answer = (of) => `${of} of Monday`;
    });
    afterEach(() => {
      onlineManager.setOnline(true);
    });

    it('gives a page its answer the next day too, asks nothing, and shows no error of asking', async () => {
      const first = new QueryClient();
      const stop = keepAnswers(first);
      const taxKey = () => ['ledger', 'tax-year', [new Date().toDateString()]];
      const ahead = () => ['calendar', aroundKey()];
      const aroundKey = () => {
        const { start, end } = aroundToday(new Date().toISOString().slice(0, 10));
        return `/calendar?start=${start}&end=${end}`;
      };
      const events = () => {
        const today = new Date().toISOString().slice(0, 10);
        return ['calendar', `/calendar?start=${today}&end=${addDays(today, 92)}&symbols=AAA`];
      };
      const bar = (end: number) => [
        'indicator',
        'ema',
        { end, id: 'ema', start: 1, symbol: 'AAA' },
      ];
      const offs = [
        read(first, taxKey(), 'tax').subscribe(() => undefined),
        read(first, ahead(), 'calendar').subscribe(() => undefined),
        read(first, events(), 'events').subscribe(() => undefined),
        read(first, bar(5), 'five').subscribe(() => undefined),
        read(first, bar(6), 'six').subscribe(() => undefined),
      ];
      await settle();
      offs.forEach((off) => {
        off();
      });
      stop();

      vi.setSystemTime(MONDAY + DAY); // and a new month
      answer = null;
      const next = new QueryClient();
      next.mount(); // as the app's provider does: it hears that the computer is back
      // Asked before the silence was known: its error goes when its answer is put back.
      const tax = read(next, taxKey(), 'tax');
      tax.subscribe(() => undefined);
      await settle();
      expect(tax.getCurrentResult().status).toBe('error');
      // Not asked yet: it waits for what another answer says.
      const waits = new QueryObserver(next, {
        queryKey: bar(6),
        queryFn: () => '',
        enabled: false,
      });
      waits.subscribe(() => undefined);
      const back = showKept(next);
      await settle();
      expect(waits.getCurrentResult().data).toBe('six of Monday');
      expect(tax.getCurrentResult()).toMatchObject({
        status: 'success',
        data: 'tax of Monday',
        dataUpdatedAt: MONDAY,
      });
      // A page opened only now, and an indicator: the newest bar's alone.
      const [calendar, soon, old, newest] = [
        read(next, ahead(), 'calendar'),
        read(next, events(), 'events'),
        read(next, bar(5), 'five'),
        read(next, bar(6), 'six'),
      ];
      for (const one of [calendar, soon, old, newest]) one.subscribe(() => undefined);
      await settle();
      expect(calendar.getCurrentResult().data).toBe('calendar of Monday');
      expect(soon.getCurrentResult().data).toBe('events of Monday');
      expect(newest.getCurrentResult().data).toBe('six of Monday');
      expect(old.getCurrentResult()).toMatchObject({ status: 'pending', fetchStatus: 'paused' });
      expect(onScreen(next)).toEqual({ at: MONDAY, missing: true });

      answer = (of) => `${of} of Tuesday`;
      back();
      await settle();
      expect(tax.getCurrentResult().data).toBe('tax of Tuesday');
      expect(old.getCurrentResult().data).toBe('five of Tuesday');
      next.unmount();
    });

    it('ends no reading that is on its way: it arrives, or is filled when it fails', async () => {
      const first = new QueryClient();
      const stop = keepAnswers(first);
      const off = read(first, ['value'], 'value').subscribe(() => undefined);
      await settle();
      off();
      stop();
      const client = new QueryClient();
      const ends: { arrive: (v: string) => void; fail: (e: Error) => void }[] = [];
      const slow = (key: string) => {
        const observer = new QueryObserver(client, {
          queryKey: [key],
          queryFn: ({ signal }) =>
            new Promise<string>((arrive, fail) => {
              signal.addEventListener('abort', () => {
                fail(new Error('aborted'));
              });
              ends.push({ arrive, fail });
            }),
          retry: false,
        });
        observer.subscribe(() => undefined);
        return observer;
      };
      const [value, tab] = [slow('value'), slow('a slow tab')];
      const back = showKept(client); // one answer that was late
      await settle();
      expect(value.getCurrentResult().data).toBe('value of Monday');
      expect(tab.getCurrentResult().fetchStatus).toBe('fetching');
      ends[0]?.fail(new ServerDownError());
      ends[1]?.arrive('eight seconds later');
      await settle();
      expect(value.getCurrentResult()).toMatchObject({
        status: 'success',
        data: 'value of Monday',
      });
      expect(tab.getCurrentResult().data).toBe('eight seconds later');
      expect(isAllKept(client)).toBe(true);
      const broken = new QueryObserver(client, {
        queryKey: ['broken'],
        queryFn: () => Promise.reject(new Error('500')),
        retry: false,
        networkMode: 'always',
      });
      broken.subscribe(() => undefined);
      await settle();
      expect(isAllKept(client)).toBe(false);
      back();
    });

    it('gives nothing after seven days, and another build gives nothing of it', async () => {
      const first = new QueryClient();
      const stop = keepAnswers(first);
      const off = read(first, ['value'], 'value').subscribe(() => undefined);
      await settle();
      off();
      stop();
      answer = null;
      const look = async () => {
        const client = new QueryClient();
        const value = read(client, ['value'], 'value');
        const back = showKept(client);
        await settle();
        value.subscribe(() => undefined);
        await settle();
        const { data } = value.getCurrentResult();
        back();
        return data;
      };
      vi.setSystemTime(MONDAY + 7 * DAY - 1);
      expect(await look()).toBe('value of Monday');
      const script = document.createElement('script');
      script.type = 'module';
      script.setAttribute('src', '/assets/index-other.js');
      document.head.append(script);
      expect(await look()).toBeUndefined();
      script.remove();
      vi.setSystemTime(MONDAY + 7 * DAY);
      expect(await look()).toBeUndefined();
    });
  });

  it('a private network that answers for a closed ChartLab is no answer; its own refusal is', async () => {
    let answer = () => Promise.resolve(new Response('', { status: 502 }));
    stubApi({ '/api/health': () => answer() });
    await expect(apiGet('/health', (b) => b)).rejects.toBeInstanceOf(ServerDownError);
    answer = () => jsonResponse({ detail: 'Telegram refused it' }, 502);
    await expect(apiGet('/health', (b) => b)).rejects.toThrow('Telegram refused it');
  });

  it('shows the line while the computer is silent, and takes it away when it answers', async () => {
    let on = false;
    stubApi({
      '/api/health': () =>
        on
          ? jsonResponse({ status: 'ok', version: '1', offline: false, attention: 0 })
          : Promise.resolve(new Response('', { status: 502 })),
    });
    const { client } = renderWithQuery(<Away />);
    expect(await screen.findByRole('status')).toHaveTextContent('No answer from the computer.');
    on = true;
    await client.invalidateQueries({ queryKey: ['health'] });
    await waitFor(() => {
      expect(screen.queryByRole('status')).not.toBeInTheDocument();
    });
  });
});
