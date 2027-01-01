import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerWait, LedgerWaitLine } from '../api/ledger.ts';
import { setAmountsHidden } from '../components/formatNumber.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { NowOrWait } from './NowOrWait.tsx';
import { useWaits } from './useWaits.ts';

const SIDE = { year: 2026, gross: 60_000, fee: 0, unused: 0, advance: null, advance_due: null };
/** The engine's own answers by hand (tests/api/test_ledger_wait.py). */
const LOSS: LedgerWaitLine = {
  account_id: 1,
  symbol: 'DOWN',
  currency: 'ILS',
  held: 100,
  units: 100,
  price: 600,
  now: { ...SIDE, tax: -5000, stays: 65_000 },
  at_risk: 0,
  now_refused: 65_000,
  late: false,
  days: [
    {
      turn: 'year',
      day: '2027-01-01',
      days: 38,
      last: null,
      later: { ...SIDE, year: 2027, tax: 0, stays: 60_000, unused: 20_000 },
      worth: -5000,
      worth_used: 0,
      even: 650,
      even_used: 600,
      past: null,
      put_off: null,
    },
  ],
};
const ADVANCE: LedgerWaitLine = {
  ...LOSS,
  account_id: 2,
  symbol: 'AAPL',
  currency: 'USD',
  price: 1000,
  now: { ...SIDE, tax: 11_200, stays: 88_800, advance: 10_000, advance_due: '2026-07-31' },
  days: [
    {
      turn: 'half',
      day: '2026-07-01',
      days: 90,
      last: '2026-06-30',
      later: { ...SIDE, tax: 10_000, stays: 90_000, advance: 10_000, advance_due: '2027-01-31' },
      worth: 1200,
      worth_used: 1200,
      even: 984,
      even_used: 984,
      past: { share: 0.3125, periods: 2972, since: '2015-05-25' },
      put_off: 162.54,
    },
  ],
};
const WAITS: LedgerWait = {
  lines: [LOSS, ADVANCE],
  least: 100,
  max_days: 365,
  advances: true,
  rate_pct: 3.25,
  inflation_pct: 0,
  next_income: null,
  warnings: ['said already', 'new one'],
};

let waits = WAITS;
let asked: unknown[] = [];

beforeEach(() => {
  waits = WAITS;
  asked = [];
  useSettingsStore.setState(useSettingsStore.getInitialState());
  stubApi({
    '/api/ledger/accounts': {
      body: [
        { id: 1, name: 'Bank' },
        { id: 2, name: 'Broker' },
      ],
    },
    '/api/ledger/wait': (_, init) => {
      const body = JSON.parse(init?.body as string) as { holding: unknown };
      asked.push(body);
      return Promise.resolve(
        jsonResponse(body.holding === null ? waits : { ...waits, lines: waits.lines.slice(0, 1) }),
      );
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function Page() {
  const query = useWaits();
  return <NowOrWait query={query} said={['said already']} />;
}

/** A row's cells, the button's left out. */
const cells = (row: HTMLElement | undefined) =>
  [...(row?.children ?? [])].slice(0, -1).map((c) => c.textContent);

it('says what waiting is worth and how far the price may move', async () => {
  renderWithQuery(<Page />);
  const table = await screen.findByRole('table', { name: 'Now, or wait' });
  await within(table).findByText('DOWN (Bank)');
  const [, loss, advance] = within(table).getAllByRole('row');
  expect(cells(loss)).toEqual([
    'DOWN (Bank)',
    '01/01/2027, in 38 days: in 2027’s tax',
    '−₪5,000.00, or ₪0.00',
    '₪650.00 (+8.33%)',
    '—',
  ]);
  expect(cells(advance)).toEqual([
    'AAPL (Broker)',
    '01/07/2026, in 90 days: its advance is due only on 31/01/2027',
    '+₪1,200.00, and ₪162.54 of interest',
    '$984.00 (−1.60%)',
    '31.25% of 2,972 periods',
  ]);
  expect(screen.queryByText(/said already/)).not.toBeInTheDocument();
  expect(screen.getByText(/new one/)).toBeInTheDocument();
  expect(screen.getByText(/at 3\.25% a year/)).toBeInTheDocument();
  // The phone saves no settings, so it does not show them.
  const field = screen.getByLabelText('Yearly inflation until a later sale');
  expect(field.closest('[data-edits]')).not.toBeNull();
});

it('says an advance that is not the same on both sides, in the year and past it', async () => {
  const [half] = ADVANCE.days;
  if (half === undefined) throw new Error('no day');
  const later = { ...half.later, advance: 12_500 };
  waits = {
    ...WAITS,
    lines: [
      {
        ...ADVANCE,
        now: { ...ADVANCE.now, advance: 0 },
        days: [
          { ...half, later },
          { ...half, turn: 'year', later: { ...later, year: 2027, advance_due: '2027-07-31' } },
        ],
      },
    ],
  };
  renderWithQuery(<Page />);
  const said = 'its advance is ₪12,500.00 on 31/01/2027, not ₪0.00 on 31/07/2026';
  expect(await screen.findByText(new RegExp(`in 90 days: ${said}$`))).toBeInTheDocument();
  expect(
    screen.getByText(/in 2027’s tax, and its advance is ₪12,500\.00 on 31\/07\/2027, not/),
  ).toBeInTheDocument();
});

it('opens both sides of a holding, and asks for the units typed', async () => {
  const user = userEvent.setup();
  renderWithQuery(<Page />);
  const button = await screen.findByRole('button', { name: /Both sides of DOWN/ });
  await user.click(button);
  expect(button).toHaveAttribute('aria-expanded', 'true');
  const table = await screen.findByRole('table', { name: /Today, and later: DOWN/ });
  const row = (name: string) =>
    [...within(table).getByRole('row', { name: new RegExp(`^${name}`) }).children].map(
      (c) => c.textContent,
    );
  expect(row('Tax it adds')).toEqual(['Tax it adds', 'saves ₪5,000.00', '₪0.00']);
  expect(row('What stays')).toEqual(['What stays, a saving in it', '₪65,000.00', '₪60,000.00']);
  expect(row('Loss its year')).toEqual(['Loss its year does not use', '₪0.00', '₪20,000.00']);
  expect(row('Last day')).toEqual(['Last day to sell before it', '—', 'Ask your bank']);
  expect(row('The same, with')).toEqual([
    'The same, with later gains to use the loss',
    '—',
    'Today’s',
  ]);

  const units = screen.getByRole('textbox', { name: /Units \(of 100\)/ });
  await user.clear(units);
  await user.type(units, '40');
  await waitFor(() => {
    expect(asked.at(-1)).toEqual({ holding: { account_id: 1, symbol: 'DOWN' }, units: 40 });
  });
  await user.type(units, '0');
  expect(screen.getByText('Type units above 0, up to all you hold.')).toBeInTheDocument();
  await user.click(button);
  expect(screen.queryByRole('table', { name: /Today, and later/ })).not.toBeInTheDocument();
});

it('gives the end with no later gain first, whatever is larger: the price is for it', async () => {
  const [day] = LOSS.days;
  if (day === undefined) throw new Error('no day');
  waits = { ...WAITS, lines: [{ ...LOSS, days: [{ ...day, worth: 1859 }] }] };
  renderWithQuery(<Page />);
  expect(await screen.findByText('+₪1,859.00, or ₪0.00')).toBeInTheDocument();
  const read = screen.getByText(/^What stays after the fee/);
  expect(read).toHaveTextContent('The price is for the first.');
  expect(read).toHaveTextContent('nor next year’s dividends');
});

it('hides the price that leaves the same with the amounts: the cost can be worked out of it', async () => {
  setAmountsHidden(true);
  try {
    renderWithQuery(<Page />);
    const table = await screen.findByRole('table', { name: 'Now, or wait' });
    await within(table).findByText('DOWN (Bank)');
    expect(table).not.toHaveTextContent(/650|8\.33|984|1\.60/);
  } finally {
    setAmountsHidden(false);
  }
});

it('says what a refused loss leaves', async () => {
  waits = {
    ...WAITS,
    lines: [
      {
        ...LOSS,
        late: true,
        at_risk: 20_000,
        now_refused: 60_000,
        days: LOSS.days.map((d) => ({ ...d, turn: 'bought_back' as const, even: null })),
      },
    ],
  };
  const user = userEvent.setup();
  renderWithQuery(<Page />);
  expect(await screen.findByText(/its loss is no longer near a buy/)).toBeInTheDocument();
  expect(screen.getByText(/against a sale today with that loss refused/)).toBeInTheDocument();
  expect(screen.getByText('None does')).toBeInTheDocument();
  expect(screen.getByText(/A sale of DOWN today may settle only in January/)).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: /Both sides of DOWN/ }));
  expect(await screen.findByText(/Doing nothing pays no fee/)).toBeInTheDocument();
});

it('keeps the two typed fields, and an emptied rate is the Bank of Israel’s again', async () => {
  waits = { ...WAITS, lines: [] };
  const user = userEvent.setup();
  renderWithQuery(<Page />);
  expect(await screen.findByText(/No day within 365 days changes/)).toBeInTheDocument();
  const rate = screen.getByRole('spinbutton', { name: 'Yearly rate for an advance put off' });
  expect(rate).toHaveAttribute('placeholder', '3.25');
  await user.type(rate, '4.5{Enter}');
  expect(useSettingsStore.getState().portfolio.wait_rate_pct).toBe(4.5);
  // Half a number ("1e") reads as empty, and is no wish to clear the field.
  const half = vi.spyOn(rate as HTMLInputElement, 'validity', 'get');
  half.mockReturnValue({ badInput: true } as ValidityState);
  await user.clear(rate);
  await user.tab();
  expect(useSettingsStore.getState().portfolio.wait_rate_pct).toBe(4.5);
  expect(rate).toBeInvalid();
  half.mockRestore();
  await user.type(rate, '3');
  await user.clear(rate);
  await user.tab();
  expect(useSettingsStore.getState().portfolio.wait_rate_pct).toBeNull();
  const inflation = screen.getByRole('spinbutton', { name: 'Yearly inflation until a later sale' });
  await user.clear(inflation);
  await user.type(inflation, '2{Enter}');
  expect(useSettingsStore.getState().portfolio.wait_inflation_pct).toBe(2);
});

it('asks for no rate where every account has its tax withheld', async () => {
  waits = { ...WAITS, lines: [LOSS], advances: false };
  renderWithQuery(<Page />);
  await screen.findByRole('table', { name: 'Now, or wait' });
  expect(screen.queryByRole('spinbutton', { name: /advance put off/ })).not.toBeInTheDocument();
});
