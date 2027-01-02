import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { PORTFOLIO_DEFAULTS } from '../store/portfolioSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWallStore } from '../store/wallStore.ts';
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
  as_imported: null,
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
const HEADLINE = {
  value: 10_000,
  day: { amount: 100, base: 9900, prices: 150, dollar: -50 },
  closes_from: '2026-12-22',
  closes_to: '2026-12-23',
  still: ['ZZZ'],
  start: '2026-01-05',
  profit: 1500,
  twr_pct: 12.345,
  gain: -170.33,
  gain_pct: -5.37,
  no_gain: [],
  warnings: [] as string[],
};
const NOW = {
  account_id: 1,
  symbol: 'AAPL',
  price: 95,
  currency: 'USD',
  value: 3000,
  weight_pct: 30,
  day: { amount: 30, base: 2970, prices: 45, dollar: -15 },
  gain: -170.33,
  gain_pct: -5.37,
};
const OVERVIEW = {
  total: HEADLINE,
  accounts: { '1': HEADLINE } as Record<string, typeof HEADLINE>,
  holdings: [NOW],
};
const CSV = 'תאריך,סוג,נייר,כמות,סכום\n05/01/2026,קנייה,AAPL,10,1000\n06/01/2026,העברה,AAPL,1,1\n';

let held = HOLDINGS;
let overview: typeof OVERVIEW | null = OVERVIEW;
/** The holdings cannot be worked out: the server answers with an error. */
let broken = false;
let accounts: (typeof ACCOUNT)[] = [];
/** When the accounts are answered. */
let late = Promise.resolve();
let sent: { method: string; path: string; body: unknown }[] = [];

function record(url: URL, init?: RequestInit) {
  const body: unknown = typeof init?.body === 'string' ? JSON.parse(init.body) : null;
  sent.push({ method: init?.method ?? 'GET', path: url.pathname, body });
  return body as Record<string, unknown>;
}

/** The ledger has the file's first row already. */
let known = false;
/** The file's rows that cannot be read, after the first. */
let unread = 1;

function preview(url: URL, init?: RequestInit) {
  const body = record(url, init) as { mapping: { kinds?: Record<string, string> }; keep: number[] };
  const mapped = body.mapping.kinds?.['קנייה'] === 'buy';
  return jsonResponse({
    encoding: 'utf-8',
    delimiter: ',',
    headers: ['תאריך', 'סוג', 'נייר', 'כמות', 'סכום'],
    problem: null,
    valid: mapped && (!known || body.keep.includes(2)) ? 1 : 0,
    rows: [
      {
        line: 2,
        cells: ['05/01/2026', 'קנייה', 'AAPL', '10', '1000'],
        transaction: mapped ? { ...BUY, id: -1, note: '' } : null,
        error: mapped ? null : "the kind 'קנייה' is not mapped",
        known: mapped && known,
      },
      ...Array.from({ length: unread }, (_, i) => ({
        line: i + 3,
        cells: ['06/01/2026', 'העברה', 'AAPL', '1', '1'],
        transaction: null,
        error: "the kind 'העברה' is not mapped",
        known: false,
      })),
    ],
  });
}

beforeEach(() => {
  held = HOLDINGS;
  overview = OVERVIEW;
  broken = false;
  known = false;
  unread = 1;
  accounts = [ACCOUNT];
  late = Promise.resolve();
  sent = [];
  stubApi({
    '/api/ledger/accounts': (url, init) => {
      if (init?.method === 'POST') {
        const made = { ...(record(url, init) as typeof ACCOUNT), id: 2 };
        accounts = [...accounts, made];
        return jsonResponse(made, 201);
      }
      return late.then(() => jsonResponse(accounts));
    },
    '/api/ledger/holdings': () =>
      broken ? jsonResponse({ detail: 'A lot is missing' }, 500) : jsonResponse(held),
    '/api/ledger/overview': (url, init) => {
      record(url, init);
      return overview === null
        ? jsonResponse({ detail: 'No dollar rate' }, 422)
        : jsonResponse(overview);
    },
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
  useUiStore.setState({ toast: null, ask: null, pageTabs: {} });
  useSettingsStore.setState({ portfolio: PORTFOLIO_DEFAULTS });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const writes = () => sent.filter((s) => s.method !== 'GET');

/** Answers what asks for `path` in its own way, and leaves the rest as it was. */
function answer(path: string, how: () => Promise<Response>) {
  const answered = globalThis.fetch;
  vi.stubGlobal('fetch', (input: string | URL | Request, init?: RequestInit) => {
    const url = input instanceof Request ? input.url : String(input);
    return url.includes(path) ? how() : answered(input, init);
  });
}

describe('The Portfolio page (XY12)', () => {
  it('is marked Real and shows the holdings and their cost through format', async () => {
    const columns = ['average_cost', 'cost', 'average_cost_ils', 'cost_ils', 'lots'] as const;
    useSettingsStore.setState({
      portfolio: {
        ...PORTFOLIO_DEFAULTS,
        holdings: { ...PORTFOLIO_DEFAULTS.holdings, columns: [...columns] },
      },
    });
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
    await user.click(await screen.findByRole('button', { name: 'Delete the buy of 05/01/2026' }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Deleted the buy of 05/01/2026');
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

  it('puts back a deleted row of an import with its import and what its file gave (UI2)', async () => {
    const of = { import_id: 4, as_imported: { account_id: 1, kind: 'buy', units: 9 } };
    answer('/ledger/transactions', () => Promise.resolve(jsonResponse([{ ...BUY, ...of }])));
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await user.click(await screen.findByRole('button', { name: 'Delete the buy of 05/01/2026' }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Deleted the buy of 05/01/2026');
    });
    const bodies: unknown[] = [];
    vi.stubGlobal('fetch', (_: unknown, init?: RequestInit) => {
      if (typeof init?.body === 'string') bodies.push(JSON.parse(init.body));
      return Promise.resolve(jsonResponse({ id: 6 }, 201));
    });
    useUiStore.getState().toast?.action?.run();
    await waitFor(() => {
      expect(bodies).toEqual([expect.objectContaining({ units: 10, ...of })]);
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

  it('leaves out a row the ledger has already, unless it is marked (UI2)', async () => {
    known = true;
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await screen.findByRole('table', { name: 'Holdings' });
    await user.click(screen.getByRole('button', { name: 'Import CSV' }));
    const dialog = screen.getByRole('dialog', { name: 'Import CSV' });
    const file = new File([CSV], 'bank.csv', { type: 'text/csv' });
    await user.upload(within(dialog).getByLabelText(/CSV file/), file);
    await user.selectOptions(
      await within(dialog).findByRole('combobox', { name: 'Kind “קנייה”' }),
      'buy',
    );
    const mark = await within(dialog).findByRole('checkbox', { name: 'Import line 2 too' });
    expect(within(dialog).getByRole('button', { name: 'Import 0 rows' })).toBeDisabled();
    expect(dialog).toHaveTextContent('The ledger has 1 row already: left out unless you mark it.');
    await user.click(mark);
    await user.click(await within(dialog).findByRole('button', { name: 'Import 1 rows' }));
    await waitFor(() => {
      const imported = writes().find((w) => w.path === '/api/ledger/import');
      expect(imported?.body).toMatchObject({ keep: [2] });
    });
  });

  it('draws the first rows of a long file, and all of them when asked (UI2)', async () => {
    unread = 250;
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await screen.findByRole('table', { name: 'Holdings' });
    await user.click(screen.getByRole('button', { name: 'Import CSV' }));
    const dialog = screen.getByRole('dialog', { name: 'Import CSV' });
    const file = new File([CSV], 'bank.csv', { type: 'text/csv' });
    await user.upload(within(dialog).getByLabelText(/CSV file/), file);
    const table = await within(dialog).findByRole('table', { name: 'Import preview' });
    expect(table.querySelectorAll('tbody tr')).toHaveLength(200);
    await user.click(within(dialog).getByRole('button', { name: 'Show all 251 rows' }));
    expect(table.querySelectorAll('tbody tr')).toHaveLength(251);
    expect(within(dialog).queryByRole('button', { name: /^Show all/ })).toBeNull();
  });

  it('has a row of a long tab’s sections, as they are drawn, and none on a short one (UI2)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    const row = await screen.findByRole('navigation', { name: 'Holdings sections' });
    await waitFor(() => {
      expect(within(row).getAllByRole('button').at(-1)).toHaveTextContent('Transactions');
    });
    expect(within(row).getAllByRole('button')[0]).toHaveAttribute('aria-current', 'location');
    await user.click(within(row).getByRole('button', { name: 'Transactions' }));
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Transactions' })).toHaveFocus();
    });
    await user.click(screen.getByRole('button', { name: 'Check splits' }));
    expect(await within(row).findByRole('button', { name: 'Split proposals' })).toBeVisible();
    // A dialog over the tab adds no section.
    const count = within(row).getAllByRole('button').length;
    await user.click(screen.getByRole('button', { name: 'Write a thesis of another symbol' }));
    expect(screen.getByRole('dialog', { name: 'Write a thesis' })).toBeVisible();
    expect(within(row).getAllByRole('button')).toHaveLength(count);
    await user.keyboard('{Escape}');
    act(() => {
      useUiStore.getState().setPageTab('portfolio', 'goals');
    });
    expect(screen.queryByRole('navigation')).toBeNull();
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
      expect(within(dialog).getByLabelText('Trade date')).toHaveValue('20/12/2026');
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
  useSettingsStore.setState({
    portfolio: {
      ...PORTFOLIO_DEFAULTS,
      holdings: { ...PORTFOLIO_DEFAULTS.holdings, columns: ['value', 'gain', 'tax'] },
    },
  });
  renderWithQuery(<PortfolioPage className={undefined} />);
  const table = await screen.findByRole('table', { name: 'Holdings' });
  const row = await within(table).findByRole('row', { name: /AAPL/ });
  await waitFor(() => {
    expect(row).toHaveTextContent('−₪42.58');
  });
  expect(row).toHaveTextContent('₪3,000.00');
  expect(row).toHaveTextContent('−₪170.33');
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

describe('The portfolio’s face (QW4)', () => {
  const second = { id: 2, name: 'Broker', currency: 'USD', kind: 'brokerage' };
  const TWO = {
    total: HEADLINE,
    accounts: { '1': HEADLINE, '2': { ...HEADLINE, value: 7000 } },
    holdings: [
      NOW,
      {
        ...NOW,
        account_id: 2,
        symbol: 'MSFT',
        value: 7000,
        weight_pct: 60,
        gain: 200,
        gain_pct: 4,
      },
    ],
  };
  const two = () => {
    accounts = [ACCOUNT, second];
    held = {
      ...HOLDINGS,
      holdings: HOLDINGS.holdings.flatMap((h) => [h, { ...h, account_id: 2, symbol: 'MSFT' }]),
    };
    overview = TWO;
  };
  const kpi = (name: string) => screen.getByText(name, { selector: 'dt' }).parentElement;

  it('says the value, the day, and both gains, with the dates of the closes', async () => {
    renderWithQuery(<PortfolioPage className={undefined} />);
    expect(await screen.findByText('Prices of 22/12/2026 to 23/12/2026.')).toBeInTheDocument();
    expect(kpi('Value')).toHaveTextContent('Value₪10,000.00All accounts');
    const day = kpi('Day’s change');
    expect(day).toHaveTextContent('+₪100.00+1.01% · 23/12/2026');
    expect(day).toHaveAttribute('data-dir', 'up');
    expect(day?.title).toContain('From the prices: +₪150.00\nFrom the dollar: −₪50.00');
    expect(day?.title).toContain('ZZZ');
    expect(kpi('Gain since the start')).toHaveTextContent('+₪1,500.00+12.35% time-weighted');
    expect(kpi('Gain on what is held')).toHaveTextContent('−₪170.33−5.37% of its cost');
  });

  it('follows the account chosen, and every account where a tab is always of all', async () => {
    two();
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await user.selectOptions(await screen.findByRole('combobox', { name: 'Account' }), '2');
    expect(kpi('Value')).toHaveTextContent('₪7,000.00Broker');
    const table = screen.getByRole('table', { name: 'Holdings' });
    expect(within(table).queryByRole('columnheader', { name: 'Account' })).toBeNull();
    await user.click(screen.getByRole('tab', { name: 'Allocation' }));
    expect(kpi('All accounts')).toHaveTextContent('₪10,000.00');
    expect(screen.queryByRole('combobox', { name: 'Account' })).toBeNull();
    await user.click(screen.getByRole('tab', { name: 'Holdings' }));
    expect(kpi('Value')).toHaveTextContent('₪7,000.00Broker');
  });

  it('is one line off Holdings and Performance: the value and three percents (DP1)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Risk' }));
    expect(screen.getByRole('region', { name: 'Portfolio value' })).toHaveTextContent(
      'All accounts₪10,000.00Day+1.01%Since the start+12.35%On what is held−5.37%Prices of 22/12/2026 to 23/12/2026.',
    );
    expect(kpi('Day')?.title).toContain('Day’s change: +₪100.00\n');
    expect(kpi('Day')?.title).toContain('ZZZ');
    await user.click(screen.getByRole('tab', { name: 'Performance' }));
    expect(kpi('Value')).toHaveTextContent('₪10,000.00All accounts');
  });

  it('says once, above the tabs, what the numbers of the account shown stand on (DP1)', async () => {
    two();
    const cost = (s: string) => `${s}: no price, counted at its cost`;
    overview = {
      ...TWO,
      total: { ...HEADLINE, warnings: [cost('AAPL'), cost('MSFT')] },
      accounts: {
        '1': { ...HEADLINE, warnings: [cost('AAPL')] },
        '2': { ...HEADLINE, warnings: [cost('MSFT')] },
      },
    };
    held = { ...held, warnings: [cost('AAPL'), 'Only the tab says it'] as never[] };
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    expect(await screen.findByText('Only the tab says it')).toBeVisible();
    expect(screen.getAllByText(cost('AAPL'))).toHaveLength(1);
    expect(screen.getByRole('tabpanel')).not.toHaveTextContent(cost('AAPL'));
    // Another account's page does not say it above, so the tab does.
    await user.selectOptions(screen.getByRole('combobox', { name: 'Account' }), '2');
    expect(screen.getByText(cost('MSFT'))).toBeVisible();
    expect(screen.getByRole('tabpanel')).toHaveTextContent(cost('AAPL'));
    // A tab of every account together says it of them all, whatever account Holdings shows.
    await user.click(screen.getByRole('tab', { name: 'Allocation' }));
    expect(screen.getByText(cost('AAPL'))).toBeVisible();
    expect(screen.getByText(cost('MSFT'))).toBeVisible();
  });

  it('leaves every warning in its tab when the value could not be read (DP1)', async () => {
    overview = null;
    held = { ...HOLDINGS, warnings: ['AAPL: no price, counted at its cost'] as never[] };
    renderWithQuery(<PortfolioPage className={undefined} />);
    expect(await screen.findByText('AAPL: no price, counted at its cost')).toBeVisible();
  });

  it('copies the holdings as shown, with the full numbers (DP1)', async () => {
    two();
    const user = userEvent.setup();
    const { portfolio, set } = useSettingsStore.getState();
    set({
      portfolio: {
        ...portfolio,
        holdings: {
          view: 'table',
          columns: ['day', 'gain'],
          sort: { column: 'value', descending: true },
        },
      },
    });
    renderWithQuery(<PortfolioPage className={undefined} />);
    await user.click(await screen.findByRole('button', { name: 'Copy for Excel: Holdings' }));
    const cells = (await navigator.clipboard.readText()).split('\r\n').map((r) => r.split('\t'));
    expect(cells).toEqual([
      ['symbol', 'account', 'currency', 'day_ils', 'day_pct', 'gain_ils'],
      ['MSFT', 'Broker', 'USD', '30', String((100 * 30) / 2970), '200'],
      ['AAPL', 'Bank', 'USD', '30', String((100 * 30) / 2970), '-170.33'],
    ]);
    expect(useUiStore.getState().toast?.message).toBe('Copied Holdings');
  });

  it('sorts by a header, adds the rows up and keeps the columns picked', async () => {
    two();
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    const table = await screen.findByRole('table', { name: 'Holdings' });
    const order = () =>
      within(table)
        .getAllByRole('row')
        .map((r) => /AAPL|MSFT|Total/.exec(r.textContent)?.[0]);
    expect(order()).toEqual([undefined, 'AAPL', 'MSFT', 'Total']);
    expect(within(table).getAllByRole('row').at(-1)).toHaveTextContent(
      'Total+₪60.00 (+1.01%)₪10,000.0090.00%+₪29.67',
    );
    await user.click(within(table).getByRole('button', { name: 'Value (₪)' }));
    await user.click(within(table).getByRole('button', { name: /^Value/ }));
    expect(order()).toEqual([undefined, 'MSFT', 'AAPL', 'Total']);
    expect(within(table).getByRole('columnheader', { name: /^Value/ })).toHaveAttribute(
      'aria-sort',
      'descending',
    );
    await user.click(screen.getByRole('button', { name: 'Holdings columns' }));
    await user.click(screen.getByRole('menuitemcheckbox', { name: 'Weight' }));
    expect(within(table).queryByRole('columnheader', { name: 'Weight' })).toBeNull();
    expect(useSettingsStore.getState().portfolio.holdings).toEqual({
      columns: ['units', 'price', 'day', 'value', 'gain', 'gain_pct'],
      sort: { column: 'value', descending: true },
      view: 'table',
    });
  });

  it('shows the holdings as a map: by value, coloured by the day or the gain, with the arrows (QW5)', async () => {
    two();
    const fund = { id: 3, name: 'Pension', currency: 'ILS', kind: 'pension' };
    accounts = [...accounts, fund];
    overview = {
      total: { ...HEADLINE, value: 14_000 },
      accounts: {
        '1': { ...HEADLINE, value: 4000 },
        '2': { ...HEADLINE, value: 7000 },
        '3': { ...HEADLINE, value: 3000, still: ['Pension'] },
      },
      holdings: TWO.holdings,
    };
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await user.click(await screen.findByRole('radio', { name: 'Map' }));
    expect(screen.queryByRole('table', { name: 'Holdings' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Holdings columns' })).toBeNull();
    const map = screen.getByRole('group', {
      name: 'Holdings by value, coloured by the day’s change',
    });
    const [msft, aapl] = within(map).getAllByRole('button').reverse();
    expect(msft).toHaveAccessibleName(
      'MSFT +1.01%: Broker; ₪7,000.00, 50.00% of the portfolio; day’s change +₪30.00',
    );
    expect(aapl).toHaveAccessibleName(/^AAPL \+1\.01%: Bank; ₪3,000\.00, 21\.43%/);
    // The cash is what an account holds beside its holdings; with no price it has no colour.
    const rest = within(map).getAllByRole('img');
    expect(rest.map((r) => r.getAttribute('aria-label'))).toEqual([
      'Cash, Bank: ₪1,000.00, 7.14% of the portfolio; no day’s change known',
      'Pension: ₪3,000.00, 21.43% of the portfolio; no day’s change known',
    ]);
    expect(rest[0]?.style.background).toBe('');
    expect(msft?.style.background).toContain('gain-fill');
    // One Tab stop, which the arrows move.
    expect([msft, aapl].filter((b) => b?.tabIndex === 0)).toHaveLength(1);
    act(() => {
      msft?.focus();
    });
    await user.keyboard('{ArrowRight}');
    expect(aapl).toHaveFocus();
    expect(aapl).toHaveAttribute('tabindex', '0');
    // Alt+← stays the browser's Back.
    expect(fireEvent.keyDown(aapl as HTMLElement, { key: 'ArrowLeft', altKey: true })).toBe(true);
    expect(aapl).toHaveFocus();

    await user.click(screen.getByRole('radio', { name: 'Gain' }));
    expect(aapl).toHaveAccessibleName(/^AAPL −5\.37%: .*; gain −₪170\.33$/);
    expect(aapl?.style.background).toContain('loss-fill');
    // Outside the universe there is no chart: its prices, as in the table.
    await user.click(aapl as HTMLElement);
    expect(await screen.findByRole('dialog')).toHaveTextContent('AAPL');
    expect(useSettingsStore.getState().portfolio.holdings.view).toBe('map');
  });

  it('a value that cannot be computed is said, with the holdings, and is not asked for on and on', async () => {
    overview = null;
    renderWithQuery(<PortfolioPage className={undefined} />);
    expect(await screen.findByText('No dollar rate')).toBeInTheDocument();
    expect(await screen.findByRole('table', { name: 'Holdings' })).toHaveTextContent('AAPL');
    await screen.findByRole('table', { name: 'Transactions' });
    expect(sent.filter((s) => s.path.endsWith('/overview')).length).toBeLessThan(5);
  });

  it('a cost not known in shekels leaves no partial total (QW4)', async () => {
    const [known] = HOLDINGS.holdings;
    held = {
      ...HOLDINGS,
      holdings: [known, { ...known, symbol: 'OLD', cost_ils: null }],
    } as unknown as typeof HOLDINGS;
    useSettingsStore.setState({
      portfolio: {
        ...PORTFOLIO_DEFAULTS,
        holdings: { ...PORTFOLIO_DEFAULTS.holdings, columns: ['cost_ils'] },
      },
    });
    renderWithQuery(<PortfolioPage className={undefined} />);
    const table = await screen.findByRole('table', { name: 'Holdings' });
    expect(within(table).getAllByRole('row').at(-1)).toHaveTextContent(/^Total—$/);
  });

  it('why the tax failed is said only beside its column', async () => {
    answer('/ledger/if-sold', () => Promise.resolve(jsonResponse({ detail: 'No CPI' }, 422)));
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await user.click(await screen.findByRole('button', { name: 'Holdings columns' }));
    await user.click(screen.getByRole('menuitemcheckbox', { name: 'Tax if sold (₪)' }));
    expect(await screen.findByText('Tax if sold: No CPI')).toBeInTheDocument();
    await user.click(screen.getByRole('menuitemcheckbox', { name: 'Tax if sold (₪)' }));
    expect(screen.queryByText('Tax if sold: No CPI')).toBeNull();
  });

  it('the transactions wait for no thesis and no employer', async () => {
    answer('/ledger/theses', () => new Promise(() => undefined));
    answer('/ledger/employer', () => new Promise(() => undefined));
    renderWithQuery(<PortfolioPage className={undefined} />);
    expect(await screen.findByRole('table', { name: 'Transactions' })).toHaveTextContent('AAPL');
    expect(screen.getByRole('table', { name: 'Cash and balances' })).toBeInTheDocument();
  });

  it('a Model’s dollars with no rate are said for it alone', async () => {
    accounts = [ACCOUNT, { id: 3, name: 'Idea', currency: 'USD', kind: 'model' }];
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    await screen.findByText(/^Prices of /);
    expect(kpi('Value')).toHaveTextContent('₪10,000.00Every real account');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Account' }), '3');
    expect(
      screen.getByText('No Bank of Israel dollar rate: the value of Idea in shekels needs it.'),
    ).toBeInTheDocument();
  });

  it('the Wall is opened on what the table shows, a Model’s symbols among them', async () => {
    const [row] = HOLDINGS.holdings;
    if (row === undefined) throw new Error('no holding');
    const own = { ...row, has_bars: true };
    accounts = [ACCOUNT, { id: 3, name: 'Idea', currency: 'USD', kind: 'model' }];
    held = {
      ...HOLDINGS,
      holdings: [
        own,
        { ...own, account_id: 3, symbol: 'MSFT', chart_symbol: 'MSFT', model: true },
        {
          ...own,
          account_id: 3,
          symbol: 'FUND',
          chart_symbol: 'FUND',
          model: true,
          has_bars: false,
        },
      ],
    };
    const user = userEvent.setup();
    renderWithQuery(<PortfolioPage className={undefined} />);
    const wall = async () => {
      await user.click(screen.getByRole('button', { name: 'Wall' }));
      return useWallStore.getState().source;
    };
    await screen.findByRole('button', { name: 'Wall' });
    const symbols = ['AAPL', 'MSFT'];
    expect(await wall()).toEqual({ kind: 'symbols', name: 'Holdings, with Models', symbols });
    const account = screen.getByRole('combobox', { name: 'Account' });
    await user.selectOptions(account, '1');
    expect(await wall()).toEqual({ kind: 'watchlist', name: 'Holdings: Bank' });
    await user.selectOptions(account, '3');
    expect(await wall()).toEqual({ kind: 'symbols', name: 'Holdings: Idea', symbols: ['MSFT'] });
  });
});

it('opens the monthly report once the accounts are read too, on the last full month', async () => {
  let answer = () => {};
  late = new Promise((resolve) => {
    answer = resolve;
  });
  renderWithQuery(<PortfolioPage className={undefined} />);
  const button = screen.getByRole('button', { name: 'Monthly report' });
  // The transactions are in: with no account read they are of none, and the month was today's.
  await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
  expect(button).toBeDisabled();
  answer();
  await waitFor(() => {
    expect(button).toBeEnabled();
  });
  await userEvent.click(button);
  const months = within(screen.getByLabelText('Month')).getAllByRole('option');
  expect(screen.getByLabelText('Month')).toHaveValue(months[1]?.getAttribute('value'));
});
