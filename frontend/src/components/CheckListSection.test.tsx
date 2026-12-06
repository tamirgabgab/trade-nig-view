import { act, fireEvent, screen, within } from '@testing-library/react';

import type { ListResponse, Verdict } from '../api/tradeSize.ts';
import { renderWithQuery } from '../test/render.tsx';
import { CheckListSection } from './CheckListSection.tsx';

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });

const verdict = (passed: boolean): Verdict => ({
  passed,
  exit: false,
  loss: 25,
  day_risk: 25,
  correlated: 25,
  reasons: passed
    ? []
    : [{ code: 'duplicate', block: true, text: 'AAPL long is in today.', fix: 'Skip it.' }],
});
const ANSWER: ListResponse = {
  room: 9500,
  unspent: 0,
  account: { source: 'settings', name: null, equity: 10_000, cash: 10_000 },
  rows: [true, false].map((passed) => ({
    symbol: 'AAPL',
    side: 'long',
    slice: 2500,
    why: 'capped',
    fresh: { price: 100, age_s: 60, source: 'bar', fresh: true },
    units: 25,
    binding: 'slice',
    check: verdict(passed),
  })),
};

it('splits a budget over the rows and checks them in order', async () => {
  const sent: unknown[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn((_url: string, init?: RequestInit) => {
      sent.push(JSON.parse(init?.body as string));
      return Promise.resolve(json(ANSWER));
    }),
  );
  renderWithQuery(
    <CheckListSection symbol="AAPL" entry={100} stop={98} target={104} accountId={null} />,
  );
  const check = screen.getByRole('button', { name: 'Check the list' });
  expect(check).toBeDisabled();
  fireEvent.click(screen.getByRole('button', { name: 'Add the drawing' }));
  fireEvent.click(screen.getByRole('button', { name: 'Add the drawing' }));
  await act(async () => {
    fireEvent.click(check);
    await Promise.resolve();
  });
  expect(sent[0]).toMatchObject({
    budget: 10_000,
    account_id: null,
    rows: [
      { symbol: 'AAPL', entry: 100, stop: 98, target: 104, weight: 1 },
      { symbol: 'AAPL', entry: 100, stop: 98, target: 104, weight: 1 },
    ],
  });
  const table = await screen.findByRole('table', { name: 'Checked list' });
  const rows = within(table).getAllByRole('row').slice(1);
  expect(rows[0]).toHaveTextContent('PASS');
  expect(rows[0]).toHaveTextContent('(capped)');
  expect(rows[1]).toHaveTextContent('BLOCK');
  expect(rows[1]).toHaveTextContent('Fix: Skip it.');
  vi.unstubAllGlobals();
});
