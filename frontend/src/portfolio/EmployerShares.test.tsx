import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerAwardIn, LedgerEmployer } from '../api/ledger.ts';
import { useEquityStore } from '../store/equityStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { localToday } from '../components/lessonsView.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { EmployerShares } from './EmployerShares.tsx';
import { ExposureTable } from './ExposureTable.tsx';
import { awardIn } from './ledgerView.ts';

const RSU: LedgerEmployer['awards'][number] = {
  saved: '2026-11-20',
  id: 1,
  kind: 'rsu',
  symbol: 'ACME',
  day: '2024-02-01',
  units: 160,
  price: 0,
  vest_years: 4,
  cliff_months: 12,
  vest_every: 3,
  sold: 10,
  held: 100,
  unvested: 50,
  value: 40_000,
  unvested_value: 20_000,
  capital_from: '2026-02-01',
  next_vest: { day: '2027-02-01', units: 10 },
};
const EMPLOYER: LedgerEmployer = {
  awards: [RSU],
  value: 40_000,
  unvested_value: 20_000,
  work: 30_000,
  capital: 10_000,
  tax: 16_600,
  after_tax: 23_400,
  income_known: false,
  exposure: [
    {
      kind: 'employer',
      name: 'ACME',
      cells: [
        { share: 0, name: null },
        { share: 0.4, name: null },
        { share: 0.5, name: null },
      ],
    },
    {
      kind: 'largest',
      name: null,
      cells: [null, { share: 0.4, name: 'ACME' }, { share: 0.5, name: 'ACME' }],
    },
  ],
  warnings: ['ACME 2024-02-01: no closes before it'],
};
const NONE = { ...EMPLOYER, awards: [], exposure: [], warnings: [] };

/** The routes, with every write sent. */
function stub(data: LedgerEmployer, proposed: LedgerAwardIn[] = [], status = 200) {
  const sent: [string, string, unknown][] = [];
  const write = (url: URL, init?: RequestInit) => {
    const body = init?.body === undefined ? null : (JSON.parse(init.body as string) as unknown);
    sent.push([init?.method ?? 'GET', url.pathname, body]);
    return Promise.resolve(
      status === 200
        ? new Response(null, { status: 204 })
        : jsonResponse({ title: 'Refused', detail: 'Only 140 have vested' }, status),
    );
  };
  stubApi({
    '/api/ledger/employer': { body: data },
    '/api/ledger/awards': write,
    '/api/ledger/awards/1': write,
    '/api/ledger/awards/proposed': { body: { awards: proposed, warnings: ['1 already here'] } },
  });
  return sent;
}

beforeEach(() => {
  useUiStore.setState({ toast: null });
});

test('the awards, the sale today and what the tax stands on (RM10)', async () => {
  stub(EMPLOYER);
  renderWithQuery(<EmployerShares />);
  const row = await screen.findByRole('row', { name: /^ACME RSU/ });
  for (const text of [
    '01/02/2024',
    '160',
    '₪40,000.00',
    '₪20,000.00',
    '10 on 01/02/2027',
    '01/02/2026',
  ]) {
    expect(row).toHaveTextContent(text);
  }
  expect(
    screen.getByText(
      'Held: ₪40,000.00. Sold today: tax of ₪16,600.00, ₪23,400.00 left. Not vested: ₪20,000.00.',
    ),
  ).toBeInTheDocument();
  expect(screen.getByText(/taxed at the top rate, with no surtax/)).toBeInTheDocument();
  expect(screen.getByText(/no closes before it/)).toBeInTheDocument();
});

test('a capital loss is called one (RM10)', async () => {
  stub({ ...EMPLOYER, capital: -500, income_known: true });
  renderWithQuery(<EmployerShares />);
  expect(
    await screen.findByText(/₪500\.00 a capital loss, which saves no tax here, by section 102/),
  ).toHaveTextContent(/what it adds to the yearly income/);
});

test('a purchase is added, and a refusal keeps the form (RM10)', async () => {
  const user = userEvent.setup();
  const sent = stub(NONE, [], 422);
  renderWithQuery(<EmployerShares />);
  await user.click(screen.getByRole('button', { name: 'Add a grant or a purchase' }));
  const dialog = within(screen.getByRole('dialog', { name: 'Add employer’s shares' }));
  expect(dialog.getByRole('spinbutton', { name: 'Vests over (years)' })).toHaveValue(4);
  await user.clear(dialog.getByRole('spinbutton', { name: 'Vests over (years)' }));
  await user.click(dialog.getByRole('radio', { name: 'ESPP purchase' }));
  expect(dialog.queryByRole('spinbutton', { name: 'Vests over (years)' })).toBeNull();
  await user.type(dialog.getByRole('textbox', { name: 'Symbol' }), 'acme');
  await user.type(dialog.getByRole('textbox', { name: 'Bought on' }), '29/05/2026{Tab}');
  await user.type(dialog.getByRole('spinbutton', { name: 'Units' }), '20');
  // No price typed is no price: at 0 the whole value would be a gain (RM11's review).
  expect(dialog.getByRole('spinbutton', { name: 'Price paid for a unit' })).toHaveValue(null);
  expect(dialog.getByRole('button', { name: 'Save shares' })).toBeDisabled();
  await user.type(dialog.getByRole('spinbutton', { name: 'Price paid for a unit' }), '50.5');
  await user.click(dialog.getByRole('button', { name: 'Save shares' }));
  expect(await dialog.findByRole('alert')).toHaveTextContent('Only 140 have vested');
  expect(sent).toEqual([
    [
      'POST',
      '/api/ledger/awards',
      [
        {
          kind: 'espp',
          symbol: 'acme',
          day: '2026-05-29',
          units: 20,
          price: 50.5,
          vest_years: 4,
          cliff_months: 12,
          vest_every: 3,
          sold: 0,
        },
      ],
    ],
  ]);
});

test('an award is corrected, and deleted with an undo (RM10)', async () => {
  const user = userEvent.setup();
  const sent = stub(EMPLOYER);
  renderWithQuery(<EmployerShares />);
  await user.click(await screen.findByRole('button', { name: 'Edit ACME RSU of 01/02/2024' }));
  const dialog = within(screen.getByRole('dialog', { name: 'Edit ACME RSU of 01/02/2024' }));
  await user.clear(dialog.getByRole('spinbutton', { name: 'Units sold so far' }));
  await user.type(dialog.getByRole('spinbutton', { name: 'Units sold so far' }), '40');
  await user.click(dialog.getByRole('button', { name: 'Save shares' }));
  await waitFor(() => {
    expect(screen.queryByRole('dialog')).toBeNull();
  });
  await user.click(screen.getByRole('button', { name: 'Delete ACME RSU of 01/02/2024' }));
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toBe('Deleted ACME RSU of 01/02/2024');
  });
  useUiStore.getState().toast?.action?.run();
  await waitFor(() => {
    expect(sent).toEqual([
      ['PUT', '/api/ledger/awards/1', { ...awardIn(RSU), sold: 40, saved: undefined }],
      ['DELETE', '/api/ledger/awards/1', null],
      ['POST', '/api/ledger/awards', [awardIn(RSU)]],
    ]);
  });
});

test('a split is taken off only when the units are said to count it (RM10)', async () => {
  const user = userEvent.setup();
  const sent = stub(EMPLOYER);
  renderWithQuery(<EmployerShares />);
  await user.click(await screen.findByRole('button', { name: 'Edit ACME RSU of 01/02/2024' }));
  const dialog = within(screen.getByRole('dialog', { name: 'Edit ACME RSU of 01/02/2024' }));
  await user.click(
    dialog.getByRole('checkbox', {
      name: 'They count every split up to today (now: up to 20/11/2026)',
    }),
  );
  await user.click(dialog.getByRole('button', { name: 'Save shares' }));
  await waitFor(() => {
    expect(sent).toEqual([
      ['PUT', '/api/ledger/awards/1', { ...awardIn(RSU), saved: localToday() }],
    ]);
  });
});

test('filling from the Equity tab adds only what is ticked (RM10)', async () => {
  const user = userEvent.setup();
  const older = { ...awardIn(RSU), day: '2023-02-01', sold: 0 };
  const sent = stub(NONE, [older, awardIn(RSU)]);
  useEquityStore.setState({ rsu: 'ACME', espp: null, salary: 20_000 });
  renderWithQuery(<EmployerShares />);
  await user.click(screen.getByRole('button', { name: 'Fill from the Equity tab' }));
  const dialog = within(screen.getByRole('dialog', { name: 'Fill from the Equity tab' }));
  await user.click(await dialog.findByRole('checkbox', { name: 'ACME RSU of 01/02/2024' }));
  expect(dialog.getByText('1 already here')).toBeInTheDocument();
  await user.click(dialog.getByRole('button', { name: 'Add 1' }));
  await waitFor(() => {
    expect(sent).toEqual([['POST', '/api/ledger/awards', [older]]]);
  });
});

test('an Equity form that is not filled says what is missing (RM10)', async () => {
  const user = userEvent.setup();
  stub(NONE);
  useEquityStore.setState({ rsu: null, espp: null });
  renderWithQuery(<EmployerShares />);
  await user.click(screen.getByRole('button', { name: 'Fill from the Equity tab' }));
  expect(screen.getByText('In the Equity tab: Set the ESPP or the RSU stock.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Add 0' })).toBeDisabled();
});

test('the exposure with and without the shares; nothing with none (RM10)', async () => {
  stub(EMPLOYER);
  const { unmount } = renderWithQuery(<ExposureTable />);
  expect(await screen.findByRole('row', { name: /^The employer \(ACME\)/ })).toHaveTextContent(
    'The employer (ACME)0.00%40.00%50.00%',
  );
  expect(screen.getByRole('row', { name: /^Largest/ })).toHaveTextContent(
    'Largest holding—ACME 40.00%ACME 50.00%',
  );
  unmount();
  stub(NONE);
  const none = renderWithQuery(<ExposureTable />);
  expect(screen.queryByRole('table')).toBeNull();
  none.unmount();
  stubApi({ '/api/ledger/employer': { body: { title: 'x', detail: 'No rate' }, status: 422 } });
  renderWithQuery(<ExposureTable />);
  expect(await screen.findByRole('alert')).toHaveTextContent('Exposure to your employer: No rate');
});
