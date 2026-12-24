import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PortfolioPage } from './PortfolioPage.tsx';

const ACCOUNT = { id: 1, name: 'Bank', currency: 'ILS', kind: 'brokerage' };
const BUY = {
  id: 5,
  account_id: 1,
  day: '2026-01-05',
  kind: 'buy',
  currency: 'USD',
  symbol: 'AAPL',
  units: 10,
  price: 100,
  amount: 1000,
  fee: 2,
  tax: 0,
  ratio: null,
  to_currency: null,
  to_amount: null,
  value_date: null,
  note: 'first lot',
  import_id: null,
  warning: null,
};
const HOLDINGS = {
  holdings: [
    {
      account_id: 1,
      symbol: 'AAPL',
      name: null,
      has_bars: false,
      chart_symbol: 'AAPL',
      model: false,
      currency: 'USD',
      units: 10,
      cost: 1002,
      average_cost: 100.2,
      cost_ils: 3170.328,
      average_cost_ils: 317.0328,
      lots: [{ day: '2026-01-05', units: 10, cost: 1002, cost_ils: 3170.328 }],
    },
  ],
  cash: [{ account_id: 1, currency: 'USD', amount: -1002 }],
  balances: [],
  warnings: [],
};
const CSV = 'תאריך,סוג,נייר,כמות,סכום\n05/01/2026,קנייה,AAPL,10,1000\n06/01/2026,העברה,AAPL,1,1\n';

let held = HOLDINGS;
/** The holdings cannot be worked out: the server answers with an error. */
let broken = false;
let accounts: (typeof ACCOUNT)[] = [];
let sent: { method: string; path: string; body: unknown }[] = [];

function record(url: URL, init?: RequestInit) {
  const body: unknown = typeof init?.body === 'string' ? JSON.parse(init.body) : null;
  sent.push({ method: init?.method ?? 'GET', path: url.pathname, body });
  return body as Record<string, unknown>;
}

function preview(url: URL, init?: RequestInit) {
  const body = record(url, init) as { mapping: { kinds?: Record<string, string> } };
  const mapped = body.mapping.kinds?.['קנייה'] === 'buy';
  return jsonResponse({
    encoding: 'utf-8',
    delimiter: ',',
    headers: ['תאריך', 'סוג', 'נייר', 'כמות', 'סכום'],
    problem: null,
    valid: mapped ? 1 : 0,
    rows: [
      {
        line: 2,
        cells: ['05/01/2026', 'קנייה', 'AAPL', '10', '1000'],
        transaction: mapped ? { ...BUY, id: -1, note: '' } : null,
        error: mapped ? null : "the kind 'קנייה' is not mapped",
      },
      {
        line: 3,
        cells: ['06/01/2026', 'העברה', 'AAPL', '1', '1'],
        transaction: null,
        error: "the kind 'העברה' is not mapped",
      },
    ],
  });
}

beforeEach(() => {
  held = HOLDINGS;
  broken = false;
  accounts = [ACCOUNT];
  sent = [];
  stubApi({
    '/api/ledger/accounts': (url, init) => {
      if (init?.method === 'POST') {
        const made = { ...(record(url, init) as typeof ACCOUNT), id: 2 };
        accounts = [...accounts, made];
        return jsonResponse(made, 201);
      }
      return jsonResponse(accounts);
    },
    '/api/ledger/holdings': () =>
      broken ? jsonResponse({ detail: 'A lot is missing' }, 500) : jsonResponse(held),
    '/api/ledger/if-sold': {
      body: {
        value: 3000,
        fees: 0,
        tax: 0,
        after_tax: 3000,
        holdings: [
          { account_id: 1, symbol: 'AAPL', value: 3000, gain: -170.33, fee: 0, tax: -42.58 },
        ],
        whole: [],
        not_modelled: [],
        warnings: [],
      },
    },
    '/api/ledger/transactions': (url, init) => {
      if (init?.method === 'POST')
        return jsonResponse({ ...BUY, ...record(url, init), id: 6 }, 201);
      return jsonResponse([BUY]);
    },
    '/api/ledger/transactions/5': (url, init) => {
      record(url, init);
      return Promise.resolve(new Response(null, { status: 204 }));
    },
    '/api/ledger/imports': { body: [] },
    '/api/ledger/imports/9': (url, init) => {
      record(url, init);
      return Promise.resolve(new Response(null, { status: 204 }));
    },
    '/api/ledger/mappings': { body: {} },
    '/api/ledger/mappings/My%20bank': (url, init) => {
      record(url, init);
      return Promise.resolve(new Response(null, { status: 204 }));
    },
    '/api/ledger/health': {
      body: {
        issues: [
          {
            kind: 'no_price',
            account_id: null,
            symbol: 'AAPL',
            currency: 'USD',
            day: null,
            ratio: null,
          },
        ],
        checked: null,
      },
    },
    '/api/ledger/splits': {
      body: {
        proposals: [
          { account_id: 1, symbol: 'AAPL', day: '2026-02-01', ratio: 4, currency: 'USD' },
        ],
        employer: ['ACME: a split to count'],
        warnings: [],
      },
    },
    '/api/ledger/import/preview': preview,
    '/api/ledger/import': (url, init) => {
      record(url, init);
      return jsonResponse({ import_id: 9, saved: 1, skipped: 1 }, 201);
    },
  });
  useUiStore.setState({ toast: null, ask: null });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const writes = () => sent.filter((s) => s.method !== 'GET');

describe('The Portfolio page (XY12)', () => {
  it('is marked Real and shows the holdings at their cost through format', async () => {
    renderWithQuery(<PortfolioPage className={undefined} />);
    expect(screen.getByRole('heading', { name: 'Portfolio' })).toBeInTheDocument();
    expect(screen.getByText('Real')).toBeInTheDocument();
    const table = await screen.findByRole('table', { name: 'Holdings' });
    await within(table).findByText('No bars');
    const row = within(table).getAllByRole('row')[1];
    expect(row).toHaveTextContent('AAPL');
    expect(row).toHaveTextContent('No bars');
    // The chart cannot open it: text, not a button (FL1).
    expect(within(table).queryByRole('button', { name: 'AAPL' })).not.toBeInTheDocument();
    expect(row).toHaveTextContent('$100.20');
    expect(row).toHaveTextContent('$1,002.00');
    expect(row).toHaveTextContent('₪317.03');
    expect(row).toHaveTextContent('₪3,170.33');
    const cash = screen.getByRole('table', { name: 'Cash and balances' });
    expect(cash).toHaveTextContent('Cash in USD');
    expect(cash).toHaveTextContent('−$1,002.00');
  });

  it('opens the prices of a holding the health says has none (RM4)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await user.click(await screen.findByRole('button', { name: 'Type a price: AAPL' }));
    expect(screen.getByRole('dialog', { name: /AAPL/ })).toBeInTheDocument();
  });

  it('holdings that failed are said, not drawn empty, and the transactions stay (QW2)', async () => {
    broken = true;
    renderWithQuery(<PortfolioPage className={undefined} />);
    expect(await screen.findByRole('table', { name: 'Transactions' })).toHaveTextContent('AAPL');
    expect(screen.getByText('A lot is missing')).toBeInTheDocument();
    expect(screen.queryByRole('table', { name: 'Holdings' })).toBeNull();
  });

  it('asks for an account first when there is none', async () => {
    accounts = [];
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    expect(
      await screen.findByText(/add an account, then type its transactions/),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Import CSV' })).toBeDisabled();
    await user.click(screen.getAllByRole('button', { name: 'Add account' })[0] as HTMLElement);
    const dialog = screen.getByRole('dialog', { name: 'Add account' });
    await user.type(within(dialog).getByRole('textbox', { name: 'Name' }), 'קרן השתלמות');
    await user.selectOptions(within(dialog).getByRole('combobox', { name: 'Kind' }), 'study_fund');
    await user.click(within(dialog).getByRole('button', { name: 'Add account' }));
    expect(writes()).toEqual([
      {
        method: 'POST',
        path: '/api/ledger/accounts',
        body: { name: 'קרן השתלמות', kind: 'study_fund', currency: 'ILS' },
      },
    ]);
  });

  it('adds a transaction from the form with the fields its kind uses', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await screen.findByRole('table', { name: 'Holdings' });
    await user.click(screen.getByRole('button', { name: 'Add transaction' }));
    const dialog = screen.getByRole('dialog', { name: 'Add transaction' });
    await user.selectOptions(within(dialog).getByRole('combobox', { name: 'Kind' }), 'dividend');
    expect(within(dialog).queryByRole('spinbutton', { name: 'Units' })).not.toBeInTheDocument();
    await user.selectOptions(within(dialog).getByRole('combobox', { name: 'Currency' }), 'USD');
    await user.type(within(dialog).getByRole('textbox', { name: 'Symbol' }), 'AAPL');
    await user.type(within(dialog).getByRole('spinbutton', { name: 'Gross dividend' }), '2.4');
    await user.type(within(dialog).getByRole('spinbutton', { name: 'Tax withheld' }), '0.6');
    await user.click(within(dialog).getByRole('button', { name: 'Add transaction' }));
    await waitFor(() => {
      expect(writes()).toHaveLength(1);
    });
    expect(writes()[0]).toMatchObject({
      method: 'POST',
      path: '/api/ledger/transactions',
      body: {
        account_id: 1,
        kind: 'dividend',
        currency: 'USD',
        symbol: 'AAPL',
        amount: 2.4,
        tax: 0.6,
        units: null,
        fee: 0,
      },
    });
  });

  it('deletes a transaction with an Undo that adds it again', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await user.click(await screen.findByRole('button', { name: 'Delete the buy of 2026-01-05' }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Deleted the buy of 2026-01-05');
    });
    useUiStore.getState().toast?.action?.run();
    await waitFor(() => {
      expect(writes()).toHaveLength(2);
    });
    expect(writes()[0]).toMatchObject({ method: 'DELETE', path: '/api/ledger/transactions/5' });
    expect(writes()[1]).toMatchObject({
      method: 'POST',
      path: '/api/ledger/transactions',
      body: { kind: 'buy', symbol: 'AAPL', units: 10, amount: 1000, fee: 2, note: 'first lot' },
    });
  });

  it('imports a CSV: mapping, preview, save the mapping, import, and Undo the import', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await screen.findByRole('table', { name: 'Holdings' });
    await user.click(screen.getByRole('button', { name: 'Import CSV' }));
    const dialog = screen.getByRole('dialog', { name: 'Import CSV' });
    const file = new File([CSV], 'bank.csv', { type: 'text/csv' });
    await user.upload(within(dialog).getByLabelText(/CSV file/), file);
    // The headers' guess maps the columns.
    const date = await within(dialog).findByRole('combobox', { name: 'Date column' });
    await waitFor(() => {
      expect(date).toHaveValue('תאריך');
    });
    expect(within(dialog).getByRole('combobox', { name: 'Kind column' })).toHaveValue('סוג');
    const button = within(dialog).getByRole('button', { name: 'Import 0 rows' });
    expect(button).toBeDisabled();
    await user.selectOptions(within(dialog).getByRole('combobox', { name: 'Kind “קנייה”' }), 'buy');
    await within(dialog).findByRole('button', { name: 'Import 1 rows' });
    const table = within(dialog).getByRole('table', { name: 'Import preview' });
    expect(table).toHaveTextContent("the kind 'העברה' is not mapped");
    expect(table).toHaveTextContent('$1,000.00');
    expect(dialog).toHaveTextContent('1 of 2 rows can be imported');

    await user.type(
      within(dialog).getByRole('textbox', { name: 'Save this mapping as' }),
      'My bank',
    );
    await user.click(within(dialog).getByRole('button', { name: 'Save mapping' }));
    await user.click(within(dialog).getByRole('button', { name: 'Import 1 rows' }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Imported 1 rows, skipped 1');
    });
    const saved = writes().find((w) => w.method === 'PUT');
    expect(saved?.path).toBe('/api/ledger/mappings/My%20bank');
    const imported = writes().find((w) => w.path === '/api/ledger/import');
    expect(imported?.body).toMatchObject({
      account_id: 1,
      file_name: 'bank.csv',
      mapping: { columns: { day: 'תאריך', kind: 'סוג' }, kinds: { קנייה: 'buy' } },
    });
    useUiStore.getState().toast?.action?.run();
    await waitFor(() => {
      expect(writes().at(-1)).toMatchObject({ method: 'DELETE', path: '/api/ledger/imports/9' });
    });
  });

  it('adds a proposed split in the holding’s currency, not the account’s', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await screen.findByRole('table', { name: 'Holdings' });
    await user.click(screen.getByRole('button', { name: 'Check splits' }));
    expect(await screen.findByText('ACME: a split to count')).toBeInTheDocument();
    await user.click(await screen.findByRole('button', { name: 'Add split' }));
    const dialog = screen.getByRole('dialog', { name: 'Add transaction' });
    expect(within(dialog).getByRole('combobox', { name: 'Currency' })).toHaveValue('USD');
    await user.click(within(dialog).getByRole('button', { name: 'Add transaction' }));
    await waitFor(() => {
      expect(writes()).toHaveLength(1);
    });
    expect(writes()[0]?.body).toMatchObject({
      kind: 'split',
      symbol: 'AAPL',
      ratio: 4,
      day: '2026-02-01',
      currency: 'USD',
    });
  });

  it('starts the form on today’s date in Israel, after midnight too', async () => {
    const zone = process.env.TZ;
    process.env.TZ = 'Asia/Jerusalem';
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-19T23:30:00Z')); // 01:30 on the 20th in Israel
    try {
      const user = userEvent.setup();
      renderWithQuery(<PortfolioPage className={undefined} />);
      await screen.findByRole('table', { name: 'Holdings' });
      await user.click(screen.getByRole('button', { name: 'Add transaction' }));
      const dialog = screen.getByRole('dialog', { name: 'Add transaction' });
      expect(within(dialog).getByLabelText('Trade date')).toHaveValue('2026-12-20');
    } finally {
      vi.useRealTimers();
      if (zone === undefined) delete process.env.TZ;
      else process.env.TZ = zone;
    }
  });

  it('maps a kind value to a tax refund', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await screen.findByRole('table', { name: 'Holdings' });
    await user.click(screen.getByRole('button', { name: 'Import CSV' }));
    const dialog = screen.getByRole('dialog', { name: 'Import CSV' });
    await user.upload(
      within(dialog).getByLabelText(/CSV file/),
      new File([CSV], 'bank.csv', { type: 'text/csv' }),
    );
    const value = await within(dialog).findByRole('combobox', { name: 'Kind “העברה”' });
    await user.selectOptions(value, 'tax_refund');
    await waitFor(() => {
      expect(sent.at(-1)?.body).toMatchObject({ mapping: { kinds: { העברה: 'tax_refund' } } });
    });
  });
});

test('the fees and tax dialog waits for the saved terms, so it never saves zeros over them', async () => {
  renderWithQuery(<PortfolioPage className={undefined} />);
  const bank = await screen.findByRole('option', { name: /^Bank/ });
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Account' }), bank);
  expect(screen.getByRole('button', { name: 'Fees & tax' })).toBeDisabled();
});

test('a holding shows its value, gain and tax if sold, and opens the simulator (RM1)', async () => {
  const user = userEvent.setup();
  renderWithQuery(<PortfolioPage className={undefined} />);
  const table = await screen.findByRole('table', { name: 'Holdings' });
  const row = await within(table).findByRole('row', { name: /AAPL/ });
  await waitFor(() => {
    expect(row).toHaveTextContent('₪3,000.00');
  });
  expect(row).toHaveTextContent('−₪170.33');
  expect(row).toHaveTextContent('−₪42.58');
  await user.click(within(row).getByRole('button', { name: 'Simulate sale of AAPL' }));
  expect(useUiStore.getState()).toMatchObject({
    modal: 'sale',
    sale: { symbol: 'AAPL', row: '1-AAPL' },
  });
  useUiStore.setState({ modal: null, sale: null });
});

test('a holding with bars opens on the chart under the symbol as typed (FL1)', async () => {
  const typed = { symbol: 'btc', chart_symbol: 'BTC-USD', has_bars: true };
  held = { ...HOLDINGS, holdings: HOLDINGS.holdings.map((h) => ({ ...h, ...typed })) };
  renderWithQuery(<PortfolioPage className={undefined} />);
  const table = await screen.findByRole('table', { name: 'Holdings' });
  const button = await within(table).findByRole('button', { name: 'btc' });
  expect(button).toHaveAttribute('data-symbol-menu', 'BTC-USD');
  await userEvent.click(button);
  expect(useChartStore.getState().symbol).toBe('BTC-USD');
  expect(useUiStore.getState().view).toBe('chart');
});

test('a new account closes its dialog without waiting for the value if sold (RM1)', async () => {
  const user = userEvent.setup();
  renderWithQuery(<PortfolioPage className={undefined} />);
  await screen.findByRole('table', { name: 'Holdings' });
  const answered = globalThis.fetch;
  vi.stubGlobal('fetch', (input: string | URL | Request, init?: RequestInit) => {
    const url = input instanceof Request ? input.url : String(input);
    return url.includes('/ledger/if-sold') ? new Promise(() => undefined) : answered(input, init);
  });
  await user.click(screen.getByRole('button', { name: 'Add account' }));
  const dialog = screen.getByRole('dialog', { name: 'Add account' });
  await user.type(within(dialog).getByRole('textbox', { name: 'Name' }), 'Second');
  await user.click(within(dialog).getByRole('button', { name: 'Add account' }));
  await waitFor(() => {
    expect(screen.queryByRole('dialog', { name: 'Add account' })).toBeNull();
  });
});

test('the employer’s shares are there with no account, with what is said of them (RM10)', async () => {
  accounts = [];
  const answered = globalThis.fetch;
  vi.stubGlobal('fetch', (input: string | URL | Request, init?: RequestInit) => {
    const url = input instanceof Request ? input.url : String(input);
    if (!url.includes('/ledger/employer')) return answered(input, init);
    const award = {
      ...{ id: 1, kind: 'rsu', symbol: 'ACME', day: '2024-02-01', units: 160, price: 0 },
      ...{ vest_years: 4, cliff_months: 12, vest_every: 3, sold: 0, saved: '2026-01-01' },
      ...{ held: 0, unvested: 160, value: 0, unvested_value: 400 },
      ...{ capital_from: '2026-02-01', next_vest: null },
    };
    const sums = { value: 0, unvested_value: 400, work: 0, capital: 0, tax: 0, after_tax: 0 };
    const rest = { income_known: true, exposure: [], warnings: ['ACME: a split'] };
    return Promise.resolve(jsonResponse({ awards: [award], ...sums, ...rest }));
  });
  renderWithQuery(<PortfolioPage className={undefined} />);
  expect(await screen.findByRole('button', { name: /^Edit ACME RSU of/ })).toBeInTheDocument();
  expect(screen.getByText('ACME: a split')).toBeInTheDocument();
  expect(screen.getByText(/add an account, then type its transactions/)).toBeInTheDocument();
});
