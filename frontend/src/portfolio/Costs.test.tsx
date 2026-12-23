import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerCosts, LedgerFund } from '../api/ledger.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { Costs } from './Costs.tsx';

const YEAR: LedgerCosts['years'][number] = {
  year: 2025,
  start: '2025-01-01',
  end: '2025-12-31',
  commissions: 100,
  conversions: -20,
  account_fees: 30,
  fund_fees: 90,
  management: 500,
  total: 700,
  share_pct: 0.35,
  income_tax: 250,
  sales_tax: 0,
};
const FUND: LedgerFund = {
  symbol: 'VOO',
  name: 'Vanguard S&P 500',
  fee_pct: 0.03,
  checked: false,
  suggested_pct: 0.03,
  source: 'https://investor.vanguard.com/voo',
  as_of: '2026-12-22',
  yearly: 12,
};
const UNKNOWN: LedgerFund = {
  ...FUND,
  symbol: 'ACWI',
  fee_pct: null,
  suggested_pct: null,
  source: null,
  as_of: null,
  yearly: null,
};
const DATA: LedgerCosts = {
  years: [YEAR, { ...YEAR, year: 2024, start: '2024-03-05', end: '2024-12-31', share_pct: null }],
  funds: [FUND, UNKNOWN],
  no_fee: ['Pension'],
  warnings: ['Shown above', 'Its own'],
};

function show(data: LedgerCosts) {
  const saved: unknown[] = [];
  let now = data;
  stubApi({
    '/api/ledger/costs': () => Promise.resolve(jsonResponse(now)),
    '/api/ledger/fund-fees': (_, init) => {
      const body = JSON.parse(init?.body as string) as Record<string, number | null>;
      saved.push(body);
      now = {
        ...now,
        funds: now.funds.map((f) => {
          const fee = body[f.symbol];
          return fee === undefined
            ? f
            : { ...f, fee_pct: fee ?? f.suggested_pct, checked: fee !== null };
        }),
      };
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
  renderWithQuery(<Costs said={['Shown above']} />);
  return saved;
}

const cells = (row: HTMLElement) =>
  within(row)
    .getAllByRole('cell')
    .map((c) => c.textContent);

test('the costs by year, the tax apart, and what is not in them', async () => {
  show(DATA);
  const table = await screen.findByRole('table', { name: 'What it costs' });
  expect(
    within(table)
      .getAllByRole('columnheader')
      .map((c) => c.textContent),
  ).toEqual(['In ₪', '2025', '2024, from 05/03/2024']);
  const row = (name: string) =>
    cells(within(table).getByRole('row', { name: new RegExp(`^${name}`) }));
  expect(row('Conversions')[0]).toBe('−₪20.00');
  expect(row('Total')[0]).toBe('₪700.00');
  expect(row('Of what you held')).toEqual(['0.35%', '—']);
  expect(row('Apart: tax on dividends and interest')[0]).toBe('₪250.00');
  expect(screen.getByText(/fee is not known: ACWI/)).toBeVisible();
  expect(screen.getByText(/no management fee: Pension/)).toBeVisible();
  expect(screen.getByText('Its own')).toBeVisible();
  expect(screen.queryByText('Shown above')).toBeNull();
});

test('a fee is typed, refused past its bound, and emptied back to the suggestion', async () => {
  const saved = show(DATA);
  const user = userEvent.setup();
  const table = await screen.findByRole('table', { name: "Funds' yearly fees" });
  const row = () => within(table).getByRole('row', { name: /VOO/ });
  expect(within(row()).getByText('Not checked')).toBeVisible();
  expect(within(row()).getByRole('link')).toHaveAttribute('href', FUND.source);
  const fee = within(row()).getByRole('spinbutton', { name: 'Yearly fee of VOO' });
  await user.clear(fee);
  await user.type(fee, '25{Enter}');
  expect(within(row()).getByText('Enter a number from 0 to 10.')).toBeVisible();
  expect(saved).toEqual([]);
  await user.clear(fee);
  await user.type(fee, '0.04{Enter}');
  await waitFor(() => {
    expect(within(row()).getByText('Checked')).toBeVisible();
  });
  expect(fee).toHaveValue(0.04);
  await user.clear(fee);
  await user.tab();
  await waitFor(() => {
    expect(within(row()).getByText('Not checked')).toBeVisible();
  });
  expect(fee).toHaveValue(0.03);
  expect(saved).toEqual([{ VOO: 0.04 }, { VOO: null }]);
});

test('half a number is refused, and the fee that was confirmed stays', async () => {
  const saved = show({ ...DATA, funds: [{ ...FUND, fee_pct: 0.04, checked: true }] });
  const user = userEvent.setup();
  const fee = await screen.findByRole('spinbutton', { name: 'Yearly fee of VOO' });
  await user.clear(fee);
  // As a browser reports "-" or "1e"; jsdom has no such text in a number field.
  const half = vi.spyOn(fee as HTMLInputElement, 'validity', 'get');
  half.mockReturnValue({ badInput: true } as ValidityState);
  await user.tab();
  expect(screen.getByText('Enter a number from 0 to 10.')).toBeVisible();
  await user.type(fee, '{Escape}');
  half.mockRestore();
  expect(fee).toHaveValue(0.04);
  expect(saved).toEqual([]);
});

test('an unknown fee left empty after half a number is no error', async () => {
  show({ ...DATA, funds: [UNKNOWN] });
  const user = userEvent.setup();
  const fee = await screen.findByRole('spinbutton', { name: 'Yearly fee of ACWI' });
  const half = vi.spyOn(fee as HTMLInputElement, 'validity', 'get');
  half.mockReturnValue({ badInput: true } as ValidityState);
  await user.click(fee);
  await user.tab();
  expect(screen.getByText('Enter a number from 0 to 10.')).toBeVisible();
  half.mockRestore();
  await user.click(fee);
  await user.tab();
  expect(screen.queryByText('Enter a number from 0 to 10.')).toBeNull();
});

test('Confirm all takes the suggestions and leaves a fee that is not known', async () => {
  const saved = show(DATA);
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Confirm all fees' }));
  await waitFor(() => {
    expect(screen.queryByRole('button', { name: 'Confirm all fees' })).toBeNull();
  });
  expect(saved).toEqual([{ VOO: 0.03 }]);
  const row = screen.getByRole('row', { name: /ACWI/ });
  expect(within(row).getByText('Not known')).toBeVisible();
  expect(within(row).getByRole('spinbutton')).toHaveValue(null);
});

test('an empty ledger shows nothing', async () => {
  show({ years: [], funds: [], no_fee: [], warnings: [] });
  await waitFor(() => {
    expect(screen.queryByRole('table')).toBeNull();
  });
});

test('a fee that was refused stays as typed, beside why, and is not "Checked"', async () => {
  stubApi({
    '/api/ledger/costs': {
      body: { ...DATA, funds: [...DATA.funds, { ...UNKNOWN, symbol: 'VT' }] },
    },
    '/api/ledger/fund-fees': (_, init) =>
      (init?.body as string).includes('VOO')
        ? jsonResponse({ title: 'x', status: 500, detail: 'Disk full' }, 500)
        : Promise.resolve(new Response(null, { status: 204 })),
  });
  renderWithQuery(<Costs said={[]} />);
  const user = userEvent.setup();
  const fee = await screen.findByRole('spinbutton', { name: 'Yearly fee of VOO' });
  await user.clear(fee);
  await user.type(fee, '0.04{Enter}');
  expect(await screen.findByRole('alert')).toHaveTextContent('Disk full');
  expect(fee).toHaveValue(0.04);
  const row = within(screen.getByRole('row', { name: /VOO/ }));
  expect(row.getByText('Not saved')).toBeVisible();
  // Nor after another fund's fee is saved.
  await user.type(screen.getByRole('spinbutton', { name: 'Yearly fee of VT' }), '1{Enter}');
  await waitFor(() => {
    expect(screen.queryByRole('alert')).toBeNull();
  });
  expect(row.getByText('Not saved')).toBeVisible();
});
