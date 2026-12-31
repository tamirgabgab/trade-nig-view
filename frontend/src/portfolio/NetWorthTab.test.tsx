import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerAsset, LedgerLoan, LedgerNetWorth, LedgerNetWorthIn } from '../api/ledger.ts';
import { localToday } from '../components/lessonsView.ts';
import { captureScenario } from '../planner/scenarioState.ts';
import { closeExplain, useExplainStore } from '../store/explainStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { TAX_PRESETS } from '../test/plannerHomeBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { NetWorthTab } from './NetWorthTab.tsx';
import { loanIn } from './worthView.ts';

/** The portfolio alone for three days. */
const WORTH: LedgerNetWorth = {
  days: ['2025-12-31', '2026-01-15', '2026-01-16'],
  parts: [{ group: 'portfolio', values: [1000, 1100, 1210] }],
  apartment: null,
  mortgage: [],
  assets: [],
  loans: [],
  warnings: [],
};
/** With an apartment bought on 2026-01-15. */
const HOUSED: LedgerNetWorth = {
  ...WORTH,
  parts: [
    ...WORTH.parts,
    { group: 'apartment', values: [0, 1e6, 1e6] },
    { group: 'mortgage', values: [0, -6e5, -6e5] },
  ],
  apartment: {
    bought: '2026-01-15',
    loan: 6.1e5,
    tracks: 3,
    value: 1e6,
    balance: 6e5,
    computed: 6e5,
    after_sale: 3.7e5,
  },
};
const CAR: LedgerAsset = {
  id: 4,
  name: 'Car',
  kind: 'vehicle',
  currency: 'ILS',
  pace_pct: -12,
  values: [
    { day: '2025-06-01', amount: 60_000 },
    { day: '2026-01-01', amount: 50_000 },
  ],
  now: 49_000,
  now_own: 49_000,
};
const LOAN: LedgerLoan = {
  id: 7,
  name: 'Loan',
  day: '2025-01-01',
  amount: 100_000,
  months: 60,
  rate_kind: 'fixed',
  rate_pct: 6,
  linked: false,
  reset_years: 5,
  repayment: 'spitzer',
  balances: [],
  now: 82_000,
  payment: 1933.28,
  rate_now_pct: 6,
  ends: '2030-01-01',
};
const TYPED: LedgerNetWorth = {
  ...WORTH,
  parts: [
    ...WORTH.parts,
    { group: 'vehicle', values: [50_500, 49_100, 49_000] },
    { group: 'loans', values: [-83_000, -82_000, -82_000] },
  ],
  assets: [CAR],
  loans: [LOAN],
};

const IF_SOLD = {
  value: 1210,
  fees: 10,
  tax: 50,
  after_tax: 1150,
  holdings: [],
  whole: ['My fund'],
  not_modelled: [],
  warnings: [],
};

const NO_SHARES = {
  awards: [] as unknown[],
  value: 0,
  unvested_value: 0,
  tax: 0,
  after_tax: 0,
  warnings: [] as string[],
};

/** The routes, with the net worths asked for and the writes sent. */
function stub(
  scenarios = [{ name: 'Mine', revision: 1 }],
  sold = IF_SOLD,
  employer = NO_SHARES,
  worth = WORTH,
  housed: () => Response | Promise<Response> = () => jsonResponse(HOUSED),
) {
  const asked: LedgerNetWorthIn[] = [];
  const sent: [string, string, unknown][] = [];
  const write = (url: URL, init?: RequestInit) => {
    const body: unknown = init?.body === undefined ? null : JSON.parse(init.body as string);
    sent.push([init?.method ?? 'GET', url.pathname, body]);
    return Promise.resolve(new Response(null, { status: 204 }));
  };
  stubApi({
    '/api/ledger/net-worth': (_url, init) => {
      const body = JSON.parse(init?.body as string) as LedgerNetWorthIn;
      asked.push(body);
      const answer = body.home == null ? jsonResponse(worth) : housed();
      return Promise.resolve(answer);
    },
    '/api/ledger/if-sold': { body: sold },
    '/api/ledger/employer': { body: employer },
    '/api/ledger/assets': write,
    '/api/ledger/assets/4': write,
    '/api/ledger/loans': write,
    '/api/ledger/loans/7': write,
    '/api/ledger/mortgage': write,
    '/api/planner/scenarios': { body: { scenarios } },
    '/api/planner/scenarios/Mine': {
      body: { name: 'Mine', revision: 1, state: captureScenario(TAX_PRESETS) },
    },
    '/api/planner/tax-presets': { body: TAX_PRESETS },
  });
  return { asked, sent };
}

const today = () => within(screen.getByRole('table', { name: 'Net worth today' }));

test('net worth is the portfolio alone without a saved scenario (XY16)', async () => {
  const { asked } = stub([]);
  renderWithQuery(<NetWorthTab />);
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('₪1,210.00');
  });
  expect(asked).toEqual([{ apartment: '', home: null }]);
  expect(today().queryByRole('row', { name: /^Apartment/ })).toBeNull();
  expect(screen.queryByRole('button', { name: /^Mortgage balance/ })).toBeNull();
});

test('the newest saved scenario adds its apartment less the mortgage (XY16)', async () => {
  const user = userEvent.setup();
  const { asked } = stub([
    { name: 'Mine', revision: 1 },
    { name: 'Older', revision: 3 },
  ]);
  renderWithQuery(<NetWorthTab />);
  await screen.findByRole('option', { name: 'Scenario: Mine' });
  expect(screen.getByRole('combobox', { name: 'Apartment' })).toHaveValue('Mine');
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('₪401,210.00');
  });
  expect(today().getByRole('row', { name: /^Mortgage balance/ })).toHaveTextContent('−₪600,000.00');
  // Asked once, with the apartment.
  expect(asked).toHaveLength(1);
  expect(asked[0]).toMatchObject({
    apartment: 'Mine',
    home: { price: expect.any(Number) as number },
  });
  await user.selectOptions(screen.getByRole('combobox', { name: 'Apartment' }), 'None');
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('₪1,210.00');
  });
});

test('if all were sold today: the tax, the fees and the apartment’s costs come off (RM1)', async () => {
  const user = userEvent.setup();
  stub();
  renderWithQuery(<NetWorthTab />);
  await waitFor(() => {
    // 1,150 of the portfolio and 370,000 of the apartment.
    expect(today().getByRole('row', { name: /^If all were sold today/ })).toHaveTextContent(
      '₪371,150.00',
    );
  });
  expect(today().getByRole('row', { name: /^Apartment’s tax/ })).toHaveTextContent('−₪30,000.00');
  // The early repayment in them is a typed percentage (MG5).
  expect(screen.getByRole('button', { name: 'Mortgage tab' })).toBeVisible();
  await user.selectOptions(screen.getByRole('combobox', { name: 'Apartment' }), 'None');
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^If all were sold today/ })).toHaveTextContent(
      '₪1,150.00',
    );
  });
  expect(screen.queryByRole('button', { name: 'Mortgage tab' })).toBeNull();
  expect(screen.getByText(/At their whole value: My fund\./)).toBeInTheDocument();
});

test('the assets and the loans are in the net worth, and in what is left of it (DH4)', async () => {
  stub([], IF_SOLD, NO_SHARES, TYPED);
  renderWithQuery(<NetWorthTab />);
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('−₪31,790.00');
  });
  expect(today().getByRole('row', { name: /^Vehicles/ })).toHaveTextContent('₪49,000.00');
  expect(today().getByRole('row', { name: /^Loans/ })).toHaveTextContent('−₪82,000.00');
  expect(today().queryByRole('row', { name: /^Real estate/ })).toBeNull();
  // 1,150 + 49,000 − 82,000, with nothing taken off the car.
  expect(today().getByRole('row', { name: /^If all were sold today/ })).toHaveTextContent(
    '−₪31,850.00',
  );
  expect(screen.getByText(/no tax or cost of selling them is counted/)).toBeInTheDocument();
  // From the last day of the year before.
  const parts = within(screen.getByRole('table', { name: 'Net worth by its parts' }));
  const cells = (name: RegExp) =>
    within(parts.getByRole('row', { name }))
      .getAllByRole('cell')
      .map((c) => c.textContent);
  expect(parts.getByRole('columnheader', { name: '31/12/2025' })).toBeInTheDocument();
  expect(cells(/^Vehicles/)).toEqual(['₪50,500.00', '₪49,000.00', '−₪1,500.00']);
  expect(cells(/^Loans/)).toEqual(['−₪83,000.00', '−₪82,000.00', '+₪1,000.00']);
  expect(cells(/^Net worth/)).toEqual(['−₪31,500.00', '−₪31,790.00', '−₪290.00']);
  // One band a part, and the last day read out.
  const chart = screen.getByRole('region', { name: 'Net worth chart' });
  expect(chart.querySelectorAll('[data-filled]')).toHaveLength(3);
  expect(chart).toHaveTextContent('16/01/2026 · Net worth −₪31,790.00 · Portfolio ₪1,210.00');
});

test('an asset is added, given a new value, deleted and put back (DH4)', async () => {
  const user = userEvent.setup();
  const { sent } = stub([], IF_SOLD, NO_SHARES, TYPED);
  renderWithQuery(<NetWorthTab />);
  await user.click(await screen.findByRole('button', { name: 'Add an asset' }));
  const dialog = () => within(screen.getByRole('dialog'));
  await user.type(dialog().getByRole('textbox', { name: 'Name' }), 'Ring');
  await user.selectOptions(dialog().getByRole('combobox', { name: 'Kind' }), 'Gold and valuables');
  await user.selectOptions(dialog().getByRole('combobox', { name: 'Currency' }), 'Dollars ($)');
  const save = () => dialog().getByRole('button', { name: 'Save asset' });
  expect(save()).toBeDisabled();
  await user.type(dialog().getByRole('spinbutton', { name: 'Value ($), row 1' }), '900');
  await user.click(save());
  await waitFor(() => {
    expect(screen.queryByRole('dialog')).toBeNull();
  });
  const day = localToday();
  expect(sent).toEqual([
    [
      'POST',
      '/api/ledger/assets',
      {
        name: 'Ring',
        kind: 'valuables',
        currency: 'USD',
        pace_pct: 0,
        values: [{ day, amount: 900 }],
      },
    ],
  ]);

  await user.click(screen.getByRole('button', { name: 'Edit Car' }));
  await user.click(dialog().getByRole('button', { name: 'Add a day' }));
  await user.type(dialog().getByRole('spinbutton', { name: 'Value (₪), row 1' }), '45000');
  await user.click(save());
  await waitFor(() => {
    expect(sent).toHaveLength(2);
  });
  const saved = { name: 'Car', kind: 'vehicle', currency: 'ILS', pace_pct: -12 };
  expect(sent[1]).toEqual([
    'PUT',
    '/api/ledger/assets/4',
    { ...saved, values: [{ day, amount: 45_000 }, ...CAR.values.toReversed()] },
  ]);

  await user.click(screen.getByRole('button', { name: 'Delete Car' }));
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toBe('Deleted Car');
  });
  useUiStore.getState().toast?.action?.run();
  await waitFor(() => {
    expect(sent.slice(2)).toEqual([
      ['DELETE', '/api/ledger/assets/4', null],
      ['POST', '/api/ledger/assets', { ...saved, values: CAR.values }],
    ]);
  });
});

test('a loan takes its terms, and a balance from the bank not before its day (DH4)', async () => {
  const user = userEvent.setup();
  const { sent } = stub([], IF_SOLD, NO_SHARES, TYPED);
  renderWithQuery(<NetWorthTab />);
  const loans = within(await screen.findByRole('table', { name: 'Loans' }));
  expect(
    loans.getByRole('row', { name: /^Loan ₪82,000.00 ₪1,933.28 6.00% 01\/01\/2030/ }),
  ).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Edit Loan' }));
  const dialog = within(screen.getByRole('dialog'));
  expect(dialog.queryByRole('spinbutton', { name: /Rate set again/ })).toBeNull();
  await user.selectOptions(dialog.getByRole('combobox', { name: 'Rate' }), 'Variable');
  expect(dialog.getByRole('spinbutton', { name: /Rate set again/ })).toHaveValue(5);
  // Emptied and then off the screen, it is not why the loan is refused.
  await user.clear(dialog.getByRole('spinbutton', { name: /Rate set again/ }));
  await user.selectOptions(dialog.getByRole('combobox', { name: 'Rate' }), 'Prime');
  const rate = dialog.getByRole('spinbutton', { name: /^Above prime/ });
  await user.clear(rate);
  await user.type(rate, '-0.5');
  await user.click(dialog.getByRole('checkbox', { name: 'The balance follows the CPI' }));
  await user.click(dialog.getByRole('button', { name: 'Add a day' }));
  await user.type(dialog.getByRole('spinbutton', { name: 'Balance (₪), row 1' }), '70000');
  const bank = dialog.getByRole('textbox', { name: 'Day of row 1' });
  const save = dialog.getByRole('button', { name: 'Save loan' });
  await user.clear(bank);
  await user.type(bank, '31/12/2024{Enter}');
  expect(save).toBeDisabled();
  expect(save).toHaveAccessibleDescription('31/12/2024 is before the loan was taken');
  await user.clear(bank);
  await user.type(bank, '05/01/2026{Enter}');
  await user.click(save);
  await waitFor(() => {
    expect(sent).toHaveLength(1);
  });
  expect(sent[0]).toEqual([
    'PUT',
    '/api/ledger/loans/7',
    {
      ...loanIn(LOAN),
      rate_kind: 'prime',
      rate_pct: -0.5,
      linked: true,
      balances: [{ day: '2026-01-05', amount: 70_000 }],
    },
  ]);
});

test('the bank’s balance of the mortgage is saved for the apartment chosen (DH4)', async () => {
  const user = userEvent.setup();
  const { sent } = stub();
  renderWithQuery(<NetWorthTab />);
  await user.click(await screen.findByRole('button', { name: 'Mortgage balance from the bank…' }));
  const dialog = within(screen.getByRole('dialog', { name: 'Mortgage balance: Mine' }));
  expect(dialog.getByText(/The Planner computes ₪600,000.00/)).toBeVisible();
  await user.click(dialog.getByRole('button', { name: 'Add a day' }));
  await user.type(dialog.getByRole('spinbutton', { name: 'Balance (₪), row 1' }), '555000');
  expect(dialog.getByText(/has 3 tracks/)).toBeVisible();
  const day = dialog.getByRole('textbox', { name: 'Day of row 1' });
  const typed = (text: string) => user.clear(day).then(() => user.type(day, text));
  await typed('14/01/2026{Enter}');
  expect(dialog.getByRole('button', { name: 'Save balances' })).toHaveAccessibleDescription(
    '14/01/2026 is before the loan was taken',
  );
  await typed('15/01/2026{Enter}');
  await user.click(dialog.getByRole('button', { name: 'Save balances' }));
  await waitFor(() => {
    expect(sent).toEqual([
      [
        'PUT',
        '/api/ledger/mortgage',
        {
          apartment: 'Mine',
          day: '2026-01-15',
          amount: 610_000,
          balances: [{ day: '2026-01-15', amount: 555_000 }],
        },
      ],
    ]);
  });
});

test('one apartment’s numbers are never under another’s name (DH4)', async () => {
  const user = userEvent.setup();
  let release: () => void = () => undefined;
  stub([{ name: 'Mine', revision: 1 }], IF_SOLD, NO_SHARES, WORTH, () => {
    if (asks++ === 0) return jsonResponse(HOUSED);
    return new Promise<Response>((resolve) => {
      release = () => {
        resolve(jsonResponse(HOUSED));
      };
    });
  });
  let asks = 0;
  renderWithQuery(<NetWorthTab />);
  await screen.findByRole('button', { name: /^Mortgage balance from the bank/ });
  await user.selectOptions(
    screen.getByRole('combobox', { name: 'Apartment' }),
    'The Planner’s Apartment tab',
  );
  expect(screen.queryByRole('button', { name: /^Mortgage balance from the bank/ })).toBeNull();
  expect(screen.queryByRole('table', { name: 'Net worth today' })).toBeNull();
  await waitFor(() => {
    expect(asks).toBe(2);
  });
  release();
  await screen.findByRole('button', { name: /^Mortgage balance from the bank/ });
});

test('an apartment that cannot be computed is said, and the rest is there (DH4)', async () => {
  const { asked } = stub(undefined, IF_SOLD, NO_SHARES, TYPED, () =>
    jsonResponse({ detail: 'The index covers 1994 to 2026' }, 422),
  );
  renderWithQuery(<NetWorthTab />);
  expect(await screen.findByText('The index covers 1994 to 2026')).toBeInTheDocument();
  expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('−₪31,790.00');
  expect(screen.getByRole('button', { name: 'Edit Car' })).toBeEnabled();
  expect(screen.queryByText('This scenario has no apartment.')).toBeNull();
  expect(asked.map((a) => a.home == null)).toEqual([false, true]);
});

test('an asset with no dollar rate has no value, and does not take the rest with it (DH4)', async () => {
  const gold = { ...CAR, id: 5, name: 'Gold', currency: 'USD' as const, now: null };
  stub([], IF_SOLD, NO_SHARES, { ...TYPED, assets: [CAR, gold] });
  renderWithQuery(<NetWorthTab />);
  const rows = within(await screen.findByRole('table', { name: 'Other assets' }));
  expect(rows.getByRole('row', { name: /^Gold/ })).toHaveTextContent('Vehicles—$50,000.00');
  expect(await today().findByRole('row', { name: /^If all were sold/ })).toHaveTextContent(
    '−₪31,850.00',
  );
});

test('what the losses would save is said, never added (RM1)', async () => {
  stub([], { ...IF_SOLD, tax: -80, after_tax: 1200 });
  renderWithQuery(<NetWorthTab />);
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^If all were sold today/ })).toHaveTextContent(
      '₪1,200.00',
    );
  });
  expect(screen.getByText(/would save ₪80.00 of this year’s tax: not counted/)).toBeInTheDocument();
});

test('the employer’s vested shares are in, before and after their tax; the rest is beside it (RM10)', async () => {
  stub([], IF_SOLD, {
    awards: [{}],
    value: 400,
    unvested_value: 300,
    tax: 150,
    after_tax: 250,
    warnings: ['ACME has no price'],
  });
  renderWithQuery(<NetWorthTab />);
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('₪1,610.00');
  });
  const shows = async (name: RegExp, text: string) => {
    expect(await today().findByRole('row', { name })).toHaveTextContent(text);
  };
  await shows(/^Employer’s shares, vested/, '₪400.00');
  await shows(/^Employer’s shares’ tax/, '−₪150.00');
  await shows(/^If all were sold today/, '₪1,400.00');
  await shows(/not vested yet, not counted/, '₪300.00');
  expect(screen.getByText('ACME has no price')).toBeInTheDocument();
  expect(screen.getByText(/Without the employer’s shares/)).toBeInTheDocument();
});

test('the employer’s shares are there with no account of value yet (RM10)', async () => {
  const sold = { ...IF_SOLD, value: 0, fees: 0, tax: 0, after_tax: 0, whole: [] };
  const shares = { ...NO_SHARES, awards: [{}], value: 400, tax: 150, after_tax: 250 };
  stub([], sold, shares, { ...WORTH, days: ['2026-01-16'], parts: [] });
  renderWithQuery(<NetWorthTab />);
  await waitFor(() => {
    expect(today().getByRole('row', { name: /^Net worth/ })).toHaveTextContent('₪400.00');
  });
  expect(today().getByRole('row', { name: /^Portfolio ₪/ })).toHaveTextContent('₪0.00');
  expect(screen.queryByRole('region', { name: 'Net worth chart' })).toBeNull();
  expect(screen.queryByText(/No value yet/)).toBeNull();
});

test('with nothing at all it says how to begin, and an asset can be added (DH4)', async () => {
  stub([], IF_SOLD, NO_SHARES, { ...WORTH, days: ['2026-01-16'], parts: [] });
  renderWithQuery(<NetWorthTab />);
  expect(await screen.findByText(/No value yet/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Add an asset' })).toBeEnabled();
});

test('the tax and the fees explain the number their row shows, a saving as 0 (WV8)', async () => {
  const user = userEvent.setup();
  stub([], { ...IF_SOLD, tax: -500, after_tax: 1200 });
  renderWithQuery(<NetWorthTab />);
  const cell = async (name: RegExp) =>
    (await screen.findByRole('row', { name })).querySelector('[data-explained]') as HTMLElement;
  await user.keyboard('{Alt>}');
  await user.click(await cell(/^Portfolio’s tax/));
  expect(useExplainStore.getState().shown?.of).toMatchObject({
    value: 0,
    parts: [{ value: -500, ask: { number: 'tax' } }],
  });
  await user.click(await cell(/^Portfolio’s fees/));
  expect(useExplainStore.getState().shown).toMatchObject({ of: { number: 'fees' }, value: 10 });
  expect(await cell(/^Portfolio’s fees/)).toHaveTextContent(/^₪10.00$/);
  expect(screen.getByRole('row', { name: /^Portfolio’s fees/ })).toHaveTextContent('−₪10.00');
  await user.keyboard('{/Alt}');
  closeExplain();
});

test('no tax at all is explained by the tax itself, not by losses (WV8)', async () => {
  stub([], { ...IF_SOLD, tax: 0 });
  renderWithQuery(<NetWorthTab />);
  const row = await screen.findByRole('row', { name: /^Portfolio’s tax/ });
  expect(row).toHaveTextContent(/₪0.00$/);
  fireEvent.click(row.querySelector('[data-explained]') as HTMLElement, { altKey: true });
  expect(useExplainStore.getState().shown?.of).toEqual({ number: 'tax' });
  closeExplain();
});
