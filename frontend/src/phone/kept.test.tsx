import { QueryClient, QueryObserver } from '@tanstack/react-query';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { apiGet, ServerDownError } from '../api/client.ts';
import type { LedgerAccount } from '../api/ledger.ts';
import { phoneCards } from '../today/cards.ts';
import { TODAY_CARDS } from '../store/generalSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { Away } from './Away.tsx';
import { onScreen } from './kept.ts';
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
    stops.push(open('quotes', 0)); // the frame's
    expect(onScreen(client).missing).toBe(false);
    stops.push(open('never read', 0));
    expect(onScreen(client)).toEqual({ at: 5000, missing: true });
    stops.forEach((stop) => {
      stop();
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
