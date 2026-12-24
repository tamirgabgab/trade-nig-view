import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerAccount, LedgerTheses, LedgerTransaction } from '../api/ledger.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { TransactionDialog } from './TransactionDialog.tsx';

const ACCOUNTS = [
  { id: 1, name: 'Broker', currency: 'USD', kind: 'brokerage' },
  { id: 2, name: 'Try', currency: 'USD', kind: 'model' },
  { id: 3, name: 'Bank', currency: 'ILS', kind: 'brokerage' },
] as LedgerAccount[];
const THESES: LedgerTheses = {
  symbols: [
    {
      symbol: 'OLD',
      held: true,
      bought: '2024-02-05',
      versions: [{ written: '2024-02-05', why: 'Cheap', sell_when: 'Dear', review: '2098-01-01' }],
    },
  ],
  next_review: '2099-01-05',
};
const FEE = { rule: 'fee', number: 5, limit: 1, since: true };
const NO_THESIS = { rule: 'thesis', number: 1, limit: 0, since: true };
type Asked = { transaction: Record<string, unknown>; thesis: boolean; instead: number };

let sent: { path: string; body: Record<string, unknown> }[] = [];
let checked: Asked[] = [];
let closed = vi.fn();

const WAS = {
  account_id: 1,
  day: '2026-07-08',
  kind: 'buy',
  currency: 'USD',
  symbol: 'OLD',
  units: 3,
  amount: 100,
  fee: 5,
  tax: 0,
  ratio: null,
  to_currency: null,
  to_amount: null,
  value_date: '2026-07-10',
  note: 'First',
} as const;
const SAVED: LedgerTransaction = {
  ...WAS,
  id: 7,
  price: 100 / 3,
  import_id: 2,
  as_imported: null,
  warning: null,
};
const SAID = { account_id: 1, day: '2026-07-08', symbol: 'OLD', side: 'buy', as_written: null };

/** What a change answers: said until then of the trade it was and of the one it is. */
const BEFORE = [
  { ...SAID, reason: 'In a hurry' },
  { ...SAID, symbol: 'NEW', reason: 'Its own' },
];

function show(broken: (asked: Asked) => object[] = () => [], edit?: LedgerTransaction) {
  sent = [];
  checked = [];
  closed = vi.fn();
  const save = (url: URL, init?: RequestInit) => {
    sent.push({ path: url.pathname, body: JSON.parse(init?.body as string) as never });
    return jsonResponse({ id: 9, said: BEFORE }, 201);
  };
  stubApi({
    '/api/ledger/theses': { body: THESES },
    '/api/ledger/transactions': save,
    '/api/ledger/transactions/7': save,
    '/api/ledger/answers': { body: [{ ...SAID, reason: 'In a hurry' }] },
    '/api/ledger/trades': save,
    '/api/ledger/rules/check': (_, init) => {
      const asked = JSON.parse(init?.body as string) as Asked;
      checked.push(asked);
      return jsonResponse(broken(asked));
    },
  });
  renderWithQuery(
    <TransactionDialog
      accounts={ACCOUNTS}
      seed={edit ?? { account_id: 1, day: '2026-07-08' }}
      edit={edit}
      onClose={closed}
    />,
  );
  return userEvent.setup();
}

const type = (name: string, value: string) => {
  fireEvent.change(screen.getByLabelText(name), { target: { value } });
};
/** Typed as Settings › Dates & time writes it, and left. */
const day = (text: string) => {
  type('Trade date', text);
  fireEvent.blur(screen.getByLabelText('Trade date'));
};
const trade = (symbol: string, fee = '') => {
  type('Symbol', symbol);
  type('Units', '1');
  type('Price per unit', '100');
  type('Commission', fee);
};
const add = (user: ReturnType<typeof userEvent.setup>) =>
  user.click(screen.getByRole('button', { name: 'Add transaction' }));

test('a buy with nothing said is saved as it was before RM9', async () => {
  const user = show();
  trade('new');
  expect(await screen.findByText('Write why you buy NEW (you can skip it)')).toBeVisible();
  await add(user);
  await waitFor(() => {
    expect(closed).toHaveBeenCalled();
  });
  expect(sent.map((s) => s.path)).toEqual(['/api/ledger/transactions']);
  expect(screen.queryByRole('status')).toBeNull();
});

test('a thesis offered is saved with its buy, and counts in the check before it', async () => {
  const user = show((asked) => (asked.thesis ? [] : [NO_THESIS]));
  trade('NEW');
  expect(await screen.findByRole('status')).toHaveTextContent('No thesis by the day of the buy');
  await user.click(screen.getByText(/^Write why you buy NEW/));
  type('Why I buy it', ' Growth ');
  type('What would make me sell', 'It slows');
  expect(screen.getByLabelText('Look at it again on')).toHaveValue('05/01/2099');
  await waitFor(() => {
    expect(screen.queryByRole('status')).toBeNull();
  });
  await add(user);
  await waitFor(() => {
    expect(closed).toHaveBeenCalled();
  });
  expect(sent).toMatchObject([
    {
      path: '/api/ledger/trades',
      body: {
        transaction: { kind: 'buy', symbol: 'NEW', units: 1, price: 100, day: '2026-07-08' },
        thesis: { why: ' Growth ', sell_when: 'It slows', review: '2099-01-05' },
        reason: '',
        as_written: null,
      },
    },
  ]);
});

test('what would make them sell, with no why, is asked about and not dropped (RM11)', async () => {
  const user = show();
  trade('NEW');
  await user.click(await screen.findByText(/^Write why you buy NEW/));
  type('What would make me sell', 'It slows');
  await add(user);
  expect(screen.getByRole('alert')).toHaveTextContent(/^Type why you buy it too/);
  expect(sent).toEqual([]);
  type('What would make me sell', '');
  expect(screen.queryByRole('alert')).toBeNull();
  await add(user);
  await waitFor(() => {
    expect(sent.map((s) => s.path)).toEqual(['/api/ledger/transactions']);
  });
});

test('another account brings its currency, and no day is before 1900 (RM11)', async () => {
  const user = show();
  const currency = screen.getByRole('combobox', { name: 'Currency' });
  const account = screen.getByRole('combobox', { name: 'Account' });
  for (const a of ACCOUNTS) {
    await user.selectOptions(account, String(a.id));
    expect(currency).toHaveValue(a.currency);
  }
  expect(new Set(ACCOUNTS.map((a) => a.currency)).size).toBe(2);
  const field = screen.getByLabelText('Trade date');
  day('31/12/1899');
  expect(field).toHaveAttribute('aria-invalid', 'true');
});

test('a broken rule asks why and never stops the row', async () => {
  const user = show(({ transaction }) => (transaction.fee === 5 ? [FEE] : []));
  trade('OLD', '5');
  expect(await screen.findByRole('status')).toHaveTextContent(
    'This breaks a rule of yours:Commission of 5.00% of the trade (at most 1.00%)',
  );
  expect(screen.queryByText(/^Write why you buy/)).toBeNull(); // OLD has a thesis
  type('Why, in a line (you can save without it)', 'In a hurry');
  await add(user);
  await waitFor(() => {
    expect(sent).toHaveLength(1);
  });
  expect(sent[0]).toMatchObject({
    path: '/api/ledger/trades',
    body: { reason: 'In a hurry', thesis: null },
  });
});

test('a reason of a rule no longer broken is not sent', async () => {
  const user = show(({ transaction }) => (transaction.fee === 5 ? [FEE] : []));
  trade('OLD', '5');
  await screen.findByRole('status');
  type('Why, in a line (you can save without it)', 'In a hurry');
  type('Commission', '0');
  await waitFor(() => {
    expect(screen.queryByRole('status')).toBeNull();
  });
  await add(user);
  await waitFor(() => {
    expect(sent.map((s) => s.path)).toEqual(['/api/ledger/transactions']);
  });
});

test('a sale shows what was written and asks whether it is the reason', async () => {
  const user = show();
  await user.selectOptions(screen.getByRole('combobox', { name: 'Kind' }), 'sell');
  trade('old');
  expect(
    await screen.findByText('You wrote that this would make you sell OLD: Dear'),
  ).toBeVisible();
  // One from before the thesis was written has nothing to be asked by.
  day('04/02/2024');
  expect(screen.queryByText(/would make you sell/)).toBeNull();
  day('08/07/2026');
  await user.selectOptions(screen.getByRole('combobox', { name: 'Is this the reason?' }), 'No');
  await add(user);
  await waitFor(() => {
    expect(sent).toMatchObject([{ path: '/api/ledger/trades', body: { as_written: false } }]);
  });
});

test('no rule and no thesis for a Model portfolio, nor for what is not a trade', async () => {
  const user = show(() => [FEE]);
  await user.selectOptions(screen.getByRole('combobox', { name: 'Account' }), '2');
  trade('NEW', '5');
  await new Promise((done) => setTimeout(done, 400));
  expect(checked).toEqual([]);
  expect(screen.queryByText(/^Write why you buy/)).toBeNull();
  await user.selectOptions(screen.getByRole('combobox', { name: 'Account' }), '1');
  await user.selectOptions(screen.getByRole('combobox', { name: 'Kind' }), 'dividend');
  type('Gross dividend', '5');
  await new Promise((done) => setTimeout(done, 400));
  expect(checked).toEqual([]);
  const dialog = screen.getByRole('dialog');
  expect(within(dialog).queryByRole('status')).toBeNull();
});

describe('changing a saved one (UI2)', () => {
  const change = (user: ReturnType<typeof userEvent.setup>) =>
    user.click(screen.getByRole('button', { name: 'Save changes' }));

  test('starts from all of it, and Undo puts it back as it was', async () => {
    const user = show(undefined, SAVED);
    expect(screen.getByRole('dialog', { name: 'Edit transaction' })).toBeVisible();
    expect(screen.getByLabelText('Symbol')).toHaveValue('OLD');
    expect(screen.getByLabelText('Units')).toHaveValue(3);
    expect(screen.getByLabelText('Price per unit')).toHaveValue(null); // 33.33…: the total is exact
    expect(screen.getByLabelText('Total amount (instead of the price)')).toHaveValue(100);
    expect(screen.getByLabelText('Note')).toHaveValue('First');
    type('Units', '4');
    await change(user);
    await waitFor(() => {
      expect(closed).toHaveBeenCalled();
    });
    expect(sent).toEqual([
      {
        path: '/api/ledger/transactions/7',
        body: { transaction: { ...WAS, price: null, units: 4 } }, // the value date is kept
      },
    ]);
    const { toast } = useUiStore.getState();
    expect(toast?.message).toBe('Changed the buy of 08/07/2026');
    toast?.action?.run();
    await waitFor(() => {
      expect(sent[1]?.body).toEqual({ transaction: WAS, restore: BEFORE });
    });
  });

  test('one word typed does not send the other', async () => {
    const user = show(() => [FEE], { ...SAVED, kind: 'sell' });
    await screen.findByLabelText('Why, in a line (you can save without it)');
    await user.selectOptions(await screen.findByLabelText('Is this the reason?'), 'Yes');
    await change(user);
    await waitFor(() => {
      expect(sent[0]?.body).toMatchObject({ as_written: true });
    });
    expect(sent[0]?.body).not.toHaveProperty('reason');
  });

  test('a new price takes the place of the total', async () => {
    const user = show(undefined, SAVED);
    type('Price per unit', '40');
    expect(screen.getByLabelText('Total amount (instead of the price)')).toHaveValue(null);
    await change(user);
    await waitFor(() => {
      expect(sent[0]?.body).toMatchObject({ transaction: { price: 40, amount: null } });
    });
  });

  test('another account leaves the currency it was made in', async () => {
    const user = show(undefined, SAVED);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Account' }), '3');
    expect(screen.getByRole('combobox', { name: 'Currency' })).toHaveValue('USD');
  });

  test('its words are there, checked without it, and sent only when typed anew', async () => {
    const user = show(() => [FEE], SAVED);
    const why = await screen.findByLabelText('Why, in a line (you can save without it)');
    await waitFor(() => {
      expect(why).toHaveValue('In a hurry');
    });
    expect(checked.at(-1)?.instead).toBe(7);
    type('Why, in a line (you can save without it)', 'A better price');
    await change(user);
    await waitFor(() => {
      expect(sent[0]?.body).toMatchObject({ reason: 'A better price' });
    });
  });

  test('a new symbol’s thesis is not written from here', async () => {
    show(() => [NO_THESIS], SAVED);
    type('Symbol', 'NEW');
    expect(await screen.findByRole('status')).toHaveTextContent('No thesis by the day of the buy');
    expect(screen.queryByText(/^Write why you buy/)).toBeNull();
  });
});
