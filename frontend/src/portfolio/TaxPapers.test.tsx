import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerHalfYear, LedgerTaxPapers } from '../api/ledger.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { abroadTable, papersTable } from './ledgerView.ts';
import { TaxPapers } from './TaxPapers.tsx';

const FIRST: LedgerHalfYear = {
  half: 1,
  end: '2026-06-30',
  due: '2026-07-31',
  report_by: '2026-07-30',
  days_left: -145,
  sales: 1,
  proceeds: 5040,
  gains: 840,
  losses: 0,
  used: 0,
  net: 840,
  advance: 210,
  with_approval: 0,
  reported: false,
  paid: null,
};
const SECOND: LedgerHalfYear = {
  ...FIRST,
  half: 2,
  end: '2026-12-31',
  due: '2027-01-31',
  report_by: '2027-01-31',
  days_left: 40,
  proceeds: 9000,
  gains: 8000,
  net: 8000,
  advance: 2000,
  with_approval: 625,
};
const ROW = {
  account_id: 2,
  symbol: 'AAPL',
  name: 'Apple Inc.',
  units: 10,
  buy_day: '2024-03-04',
  cost: 3500,
  rise: 1.2,
  adjusted: 4200,
  day: '2026-05-05',
  proceeds: 5040.123,
  gain: 840.123,
  loss: 0,
  at_risk: 0,
};
const PAPERS: LedgerTaxPapers = {
  year: 2026,
  years: [2026, 2025],
  rate_pct: 25,
  losses: 'guidance',
  carried_in: 0,
  halves: [FIRST, SECOND],
  tables: [
    { half: 1, abroad: true, rows: [ROW], proceeds: 5040.123, gain: 840.123, loss: 0 },
    {
      half: 2,
      abroad: false,
      rows: [{ ...ROW, symbol: '=L', name: null, cost: null, loss: 300, at_risk: 300 }],
      proceeds: 9000,
      gain: 8000,
      loss: 300,
    },
  ],
  abroad: {
    lines: [
      {
        income_field: 462,
        tax_field: 431,
        kind: 'dividends',
        country: 'US',
        symbols: ['AAPL', 'SPY'],
        gross: 1000.125,
        set_off: 400,
        income: 600.125,
        withheld: 150,
      },
      {
        income_field: 457,
        tax_field: 417,
        kind: 'interest',
        country: null,
        symbols: [],
        gross: 80,
        set_off: 0,
        income: 80,
        withheld: 0,
      },
      {
        income_field: 439,
        tax_field: 422,
        kind: 'sales',
        country: 'other',
        symbols: ['SAP'],
        gross: 5040,
        set_off: 0,
        income: 5040,
        withheld: null,
      },
    ],
    income: 680.125,
    withheld: 150,
  },
  accounts: [
    { account_id: 1, withholds: true, assumed: false },
    { account_id: 2, withholds: false, assumed: true },
  ],
  notes: ['Bought before 2006: another form'],
  warnings: ['An old rate', 'Said above'],
};

let papers = PAPERS;
let asked: string[] = [];
let sent: [string, string, unknown][] = [];

beforeEach(() => {
  papers = PAPERS;
  asked = [];
  sent = [];
  useSettingsStore.setState(useSettingsStore.getInitialState());
  const advances = (url: URL, init?: RequestInit) => {
    const body = typeof init?.body === 'string' ? (JSON.parse(init.body) as unknown) : null;
    sent.push([init?.method ?? 'GET', url.pathname, body]);
    return Promise.resolve(new Response(null, { status: 204 }));
  };
  stubApi({
    '/api/ledger/accounts': {
      body: [
        { id: 1, name: 'Bank', currency: 'ILS', kind: 'brokerage' },
        { id: 2, name: 'Abroad', currency: 'USD', kind: 'brokerage' },
      ],
    },
    '/api/ledger/tax-papers': (url) => {
      asked.push(url.search);
      return Promise.resolve(jsonResponse(papers));
    },
    '/api/ledger/advances/2026/1': advances,
    '/api/ledger/advances/2026/2': advances,
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

test('the half-years, the sales by the columns of the form, and whose they are', async () => {
  renderWithQuery(<TaxPapers said={['Said above']} />);
  const first = within(await screen.findByRole('group', { name: /January–June 2026/ }));
  expect(first.getByText('Report by 30/07/2026', { exact: false })).toHaveTextContent(
    'the last working day before 31/07/2026): 145 days past',
  );
  expect(first.queryByText('So far')).toBeNull();
  const second = within(screen.getByRole('group', { name: /July–December 2026/ }));
  expect(second.getByText('So far')).toBeVisible();
  expect(second.getByText('Advance').nextSibling).toHaveTextContent('₪2,000.00');
  expect(second.getByText(/₪625.00 less if the assessing officer approves/)).toBeVisible();

  const abroad = await screen.findByRole('table', {
    name: 'Form 1325: January–June 2026, issuers abroad',
  });
  await waitFor(() => {
    expect(within(abroad).getByRole('row', { name: /AAPL/ })).toHaveTextContent('Abroad');
  });
  expect(within(abroad).getByRole('row', { name: /AAPL/ })).toHaveTextContent('1.200');
  const israel = within(
    screen.getByRole('table', { name: 'Form 1325: July–December 2026, issuers in Israel' }),
  );
  expect(israel.getByText('At risk')).toHaveAttribute('title', expect.stringContaining('₪300.00'));

  expect(screen.getByText('The sales and the income from abroad of: Abroad.')).toBeVisible();
  const income = within(screen.getByRole('table', { name: 'Form 1324: Income from abroad, 2026' }));
  expect(income.getAllByRole('row').map((r) => r.textContent)).toEqual([
    expect.stringMatching(/^Income.*Tax paid abroad \(field\)$/),
    'DividendsUnited StatesAAPL, SPY₪1,000.13₪400.00₪600.13 (462)₪150.00 (431)',
    'InterestFill in₪80.00₪0.00₪80.00 (457)₪0.00 (417)',
    'Listed securities, total of the salesAnother countrySAP₪5,040.00₪0.00₪5,040.00 (439)Fill in (422)',
    'Together, without the sales₪680.13₪150.00',
  ]);
  expect(screen.getByText(/not checked: no Israeli tax withheld in Abroad\./)).toBeVisible();
  expect(screen.getByText('An old rate')).toBeVisible();
  expect(screen.queryByText('Said above')).toBeNull(); // the tab says it
  expect(screen.getByText(/The advance is 25\.00% of the net gain/)).toBeVisible();
});

test('a half-year is marked with an optional paid amount, and unmarked', async () => {
  const user = userEvent.setup();
  papers = { ...PAPERS, halves: [{ ...FIRST, reported: true, paid: 210 }, SECOND] };
  renderWithQuery(<TaxPapers />);
  const first = within(await screen.findByRole('group', { name: /January–June 2026/ }));
  expect(first.getByText('Reported')).toBeVisible();
  expect(first.getByText('Paid: ₪210.00')).toBeVisible();
  await user.click(first.getByRole('button', { name: 'Unmark as reported' }));
  await waitFor(() => {
    expect(sent).toEqual([['DELETE', '/api/ledger/advances/2026/1', null]]);
  });
  const second = within(screen.getByRole('group', { name: /July–December 2026/ }));
  const mark = second.getByRole('button', { name: 'Mark as reported' });
  await user.click(mark);
  await waitFor(() => {
    expect(sent.at(-1)).toEqual(['PUT', '/api/ledger/advances/2026/2', { paid: null }]);
  });
  const paid = second.getByRole('textbox', { name: /Advance paid/ });
  await user.type(paid, '-5');
  expect(mark).toBeDisabled();
  await user.clear(paid);
  await user.type(paid, '1999.5{Enter}');
  await waitFor(() => {
    expect(sent.at(-1)).toEqual(['PUT', '/api/ledger/advances/2026/2', { paid: 1999.5 }]);
  });
});

test('another year is asked for, and a year with no sale has nothing to mark or save', async () => {
  const user = userEvent.setup();
  renderWithQuery(<TaxPapers />);
  const year = await screen.findByRole('combobox', { name: 'Tax year' });
  papers = {
    ...PAPERS,
    year: 2025,
    halves: [
      { ...FIRST, sales: 0 },
      { ...SECOND, sales: 0 },
    ],
    tables: [],
    abroad: { lines: [], income: 0, withheld: 0 },
    accounts: [],
    notes: [],
  };
  await user.selectOptions(year, '2025');
  expect(await screen.findAllByText('No sale to report.')).toHaveLength(2);
  expect(asked.at(-1)).toBe('?year=2025');
  for (const name of [/Mark as reported/, /Download CSV/, /Print/]) {
    expect(screen.queryByRole('button', { name })).toBeNull();
  }
  expect(screen.getByText(/No taxed account with a sale/)).toBeVisible();
});

test('printing puts the sheet up, prints, and takes it away', async () => {
  const user = userEvent.setup();
  const print = vi.fn();
  vi.stubGlobal('print', print);
  renderWithQuery(<TaxPapers />);
  await user.click(await screen.findByRole('button', { name: 'Print tax papers' }));
  const sheet = within(screen.getByRole('article', { name: 'Tax papers' }));
  expect(sheet.getByText(/not the official form/)).toBeInTheDocument();
  expect(sheet.queryByText('At risk')).toBeNull(); // the form has no such mark
  expect(sheet.getByRole('table', { name: 'Half-years' })).toBeInTheDocument();
  expect(sheet.getByRole('table', { name: /Form 1324/ })).toBeInTheDocument();
  expect(sheet.getByText('An old rate')).toBeInTheDocument(); // paper has every warning
  await waitFor(() => {
    expect(print).toHaveBeenCalledOnce();
  });
  fireEvent(window, new Event('afterprint'));
  expect(screen.queryByRole('article', { name: 'Tax papers' })).toBeNull();
  expect(document.body).not.toHaveClass('printing-report');
});

test('the file has the columns of the form at full precision, and an unknown cost is empty', () => {
  const { headers, rows } = papersTable(PAPERS, new Map([[2, 'Abroad']]));
  expect(rows).toHaveLength(2);
  const cell = (row: number, name: string) => rows[row]?.[headers.indexOf(name)];
  expect(cell(0, 'Issuer')).toBe('Abroad');
  expect(cell(0, 'Proceeds (D)')).toBe(5040.123);
  expect(cell(1, 'Half-year')).toBe(2);
  expect(cell(1, 'Cost (A)')).toBeNull();
});

test('income from abroad with no sale has its own file and is printed (RM11)', async () => {
  papers = { ...PAPERS, tables: [] };
  renderWithQuery(<TaxPapers />);
  const save = await screen.findByRole('button', { name: 'Download CSV: Form 1324' });
  expect(save).toBeEnabled();
  expect(save).toHaveTextContent('Form 1324'); // told from the sales' button by eye too
  expect(screen.queryByRole('button', { name: 'Download CSV: Form 1325' })).toBeNull();
  expect(screen.getByRole('button', { name: 'Print tax papers' })).toBeEnabled();
  const { headers, rows } = abroadTable(PAPERS);
  expect(rows).toHaveLength(3);
  expect(rows[0]?.slice(0, 5)).toEqual([462, 431, 'Dividends', 'United States', 'AAPL SPY']);
  expect(rows[0]?.[headers.indexOf('Income')]).toBe(600.125);
  // What the ledger does not know is left empty, to fill in.
  expect(rows[1]?.[headers.indexOf('Country')]).toBe('');
  expect(rows[2]?.[headers.indexOf('Tax paid abroad')]).toBeNull();
});

test('a year that fails leaves the others to choose from (RM11)', async () => {
  const user = userEvent.setup();
  renderWithQuery(<TaxPapers />);
  await user.selectOptions(await screen.findByRole('combobox', { name: 'Tax year' }), '2025');
  await waitFor(() => {
    expect(asked.at(-1)).toBe('?year=2025');
  });
  papers = {} as LedgerTaxPapers; // a broken answer
  act(() => {
    useSettingsStore.setState((s) => ({
      portfolio: { ...s.portfolio, advance_remind_days: 5 }, // read again: it picks the first year
    }));
  });
  expect(await screen.findByRole('alert')).toBeVisible();
  const year = screen.getByRole('combobox', { name: 'Tax year' });
  expect(year).toHaveValue('2025');
  papers = PAPERS;
  await user.selectOptions(year, '2026');
  expect(await screen.findByText(/An old rate/)).toBeVisible();
  expect(screen.queryByRole('alert')).toBeNull();
});
