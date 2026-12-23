import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerTheses } from '../api/ledger.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { Theses } from './Theses.tsx';

const OLD = { written: '2024-03-01', why: 'Cheap', sell_when: 'Dear', review: '2025-03-01' };
const DATA: LedgerTheses = {
  symbols: [
    {
      symbol: 'AAA',
      held: true,
      bought: '2024-02-05',
      versions: [{ ...OLD, written: '2025-04-01', why: 'Still cheap', review: '2026-04-01' }, OLD],
    },
    { symbol: 'BBB', held: true, bought: '2024-02-05', versions: [] },
    {
      symbol: 'CCC',
      held: false,
      bought: null,
      versions: [{ ...OLD, sell_when: '', review: '2098-01-01' }],
    },
  ],
  next_review: '2099-01-05',
};
let sent: { method: string; path: string; body: unknown }[] = [];

beforeEach(() => {
  sent = [];
  const write = (url: URL, init?: RequestInit) => {
    const body: unknown = typeof init?.body === 'string' ? JSON.parse(init.body) : null;
    sent.push({ method: init?.method ?? 'GET', path: url.pathname, body });
    return Promise.resolve(new Response(null, { status: 204 }));
  };
  stubApi({
    '/api/ledger/theses': () => jsonResponse(DATA),
    '/api/ledger/theses/AAA': write,
    '/api/ledger/theses/CCC': write,
    '/api/ledger/theses/NEW': write,
  });
  useUiStore.setState({ toast: null, ask: null });
  renderWithQuery(<Theses />);
});

const row = async (name: RegExp) =>
  within(await screen.findByRole('table', { name: 'Theses' })).getByRole('row', { name });

test('every symbol held, with a thesis or without, and one written before any buy', async () => {
  const aaa = await row(/^AAA/);
  const texts = (el: HTMLElement) =>
    [...el.querySelectorAll('th, td')].slice(0, -1).map((c) => c.textContent.trim());
  expect(texts(aaa)).toEqual([
    'AAA',
    'Still cheap',
    'Dear',
    '01/04/2025 After the buy',
    '01/04/2026 Due',
  ]);
  expect(texts(await row(/^BBB/))).toEqual(['BBB', 'None written']);
  expect(texts(await row(/^CCC/))).toEqual([
    'CCC Not held',
    'Cheap',
    '—',
    '01/03/2024',
    '01/01/2098',
  ]);
});

test('a thesis that still holds is written again, to look at a year on', async () => {
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'The thesis of AAA still holds' }));
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toBe('AAA: look at it again on 05/01/2099');
  });
  expect(sent).toEqual([
    {
      method: 'POST',
      path: '/api/ledger/theses/AAA',
      body: { why: 'Still cheap', sell_when: 'Dear' },
    },
  ]);
});

test('an edit is the next version, with the ones before it in sight', async () => {
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Edit the thesis of AAA' }));
  const dialog = screen.getByRole('dialog', { name: 'Thesis of AAA' });
  expect(within(dialog).getByText('1 earlier version of it')).toBeVisible();
  expect(within(dialog).getByText('01/03/2024: Cheap / Dear')).toBeInTheDocument();
  // The review that was due gets the day offered.
  expect(within(dialog).getByLabelText('Look at it again on')).toHaveValue('05/01/2099');
  const why = within(dialog).getByRole('textbox', { name: 'Why I buy it' });
  await user.clear(why);
  expect(within(dialog).getByRole('button', { name: 'Save thesis' })).toBeDisabled();
  await user.type(why, 'Cash flow');
  await user.click(within(dialog).getByRole('button', { name: 'Save thesis' }));
  await waitFor(() => {
    expect(screen.queryByRole('dialog')).toBeNull();
  });
  expect(sent[0]?.body).toEqual({ why: 'Cash flow', sell_when: 'Dear', review: '2099-01-05' });
});

test('one of a symbol not bought yet, and a review still ahead stays', async () => {
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: /of another symbol/ }));
  const dialog = screen.getByRole('dialog', { name: 'Write a thesis' });
  await user.type(within(dialog).getByRole('textbox', { name: 'Symbol' }), ' new');
  await user.type(within(dialog).getByRole('textbox', { name: 'Why I buy it' }), 'Growth');
  await user.click(within(dialog).getByRole('button', { name: 'Save thesis' }));
  await waitFor(() => {
    expect(sent.map((s) => s.path)).toEqual(['/api/ledger/theses/NEW']);
  });
  await user.click(await screen.findByRole('button', { name: 'Edit the thesis of CCC' }));
  expect(screen.getByLabelText('Look at it again on')).toHaveValue('01/01/2098');
});

test('a delete is asked about first', async () => {
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Delete the thesis of CCC' }));
  expect(sent).toEqual([]);
  const ask = useUiStore.getState().ask;
  expect(ask?.message).toContain('with its earlier versions');
  ask?.run();
  await waitFor(() => {
    expect(sent).toEqual([{ method: 'DELETE', path: '/api/ledger/theses/CCC', body: null }]);
  });
});
