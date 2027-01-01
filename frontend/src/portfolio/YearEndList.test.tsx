import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerHoldingKey, LedgerYearEnd } from '../api/ledger.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { YearEndList } from './YearEndList.tsx';

const LINE = {
  account_id: 1,
  symbol: 'AAPL',
  units: 10,
  value: 8000,
  loss: 12_000,
  fee: 8,
  saving: 3000,
  at_risk: 0,
  saving_without: 3000,
  lots: null,
};
const LIST: LedgerYearEnd = {
  as_of: '2026-12-22',
  year: 2026,
  days_left: 9,
  safe_day: '2026-12-30',
  late: false,
  slow: null,
  late_symbols: [],
  min_saving: 100,
  carries: true,
  bought_back: 'mark',
  bought_back_days: 7,
  lines: [LINE, { ...LINE, symbol: 'MSFT', account_id: 2, loss: 15_000, saving: 3750 }],
  nothing: [
    { account_id: 1, symbol: 'VOO', fall: 700, reason: 'By the law it is not a loss', lots: null },
  ],
  together: {
    count: 2,
    loss: 27_000,
    fees: 16,
    saving: 5000,
    dividends: 0,
    used: 20_000,
    left: 7000,
    saving_without: 5000,
  },
  not_modelled: [],
  warnings: [],
};

let asked: LedgerHoldingKey[][] = [];
let list = LIST;

beforeEach(() => {
  asked = [];
  list = LIST;
  useSettingsStore.setState(useSettingsStore.getInitialState());
  stubApi({
    '/api/ledger/accounts': {
      body: [
        { id: 1, name: 'Bank', currency: 'ILS', kind: 'brokerage' },
        { id: 2, name: 'Broker', currency: 'ILS', kind: 'brokerage' },
      ],
    },
    '/api/ledger/holdings': {
      body: {
        holdings: [{ account_id: 1, symbol: 'AAPL', chart_symbol: 'AAPL', units: 10, lots: [] }],
        cash: [],
        balances: [],
        warnings: [],
      },
    },
    '/api/ledger/year-end': (_url, init) => {
      const body = JSON.parse(init?.body as string) as { left_out: LedgerHoldingKey[] };
      asked.push(body.left_out);
      return Promise.resolve(jsonResponse(list));
    },
  });
});

afterEach(() => {
  useUiStore.setState({ modal: null, sale: null });
  vi.unstubAllGlobals();
});

test('the lines, the joint saving and the days left; a check box asks again without its line', async () => {
  list = { ...LIST, warnings: ['AAPL: an old price', 'ZZZ: no price'] };
  renderWithQuery(<YearEndList said={['AAPL: an old price']} />);
  const table = within(await screen.findByRole('table', { name: /would lower this year's tax/ }));
  await waitFor(() => {
    expect(table.getByRole('row', { name: /MSFT/ })).toHaveTextContent('Broker');
  });
  expect(table.getByRole('row', { name: /AAPL/ })).toHaveTextContent('₪3,000.00');
  expect(table.queryByRole('columnheader', { name: 'Bought again' })).toBeNull();
  expect(screen.getByText('ZZZ: no price')).toBeInTheDocument();
  expect(screen.queryByText('AAPL: an old price')).toBeNull(); // the tab says it above
  const together = screen.getByRole('status', { name: 'The checked ones together' });
  expect(together).toHaveTextContent("2 together would save ₪5,000.00 of 2026's tax");
  expect(together).toHaveTextContent(
    '₪20,000.00 is used this year and ₪7,000.00 is carried on to later years',
  );
  expect(together).not.toHaveTextContent('refused');
  expect(screen.getByText(/^9 days to 31 December/)).toHaveTextContent('Until 30/12/2026');
  expect(screen.getByRole('table', { name: 'Down, but no tax saved' })).toHaveTextContent(
    'By the law it is not a loss',
  );
  const box = table.getByRole('checkbox', { name: 'Count MSFT (Broker) in the joint saving' });
  expect(box).toBeChecked();
  await userEvent.click(box);
  await waitFor(() => {
    expect(asked).toEqual([[], [{ account_id: 2, symbol: 'MSFT' }]]);
  });
  await userEvent.click(box);
  expect(box).toBeChecked();
  await userEvent.click(table.getByRole('button', { name: 'Simulate sale of AAPL' }));
  expect(useUiStore.getState().sale).toEqual({ symbol: 'AAPL', row: '1-AAPL' });
});

test('a loss at risk says what it saves if it is refused, or that it is not counted', async () => {
  const risky = { ...LINE, at_risk: 6000, saving_without: 1500 };
  list = { ...LIST, lines: [risky], together: { ...LIST.together, saving_without: 1500 } };
  const { unmount } = renderWithQuery(<YearEndList />);
  const row = await screen.findByRole('row', { name: /Loss at risk/ });
  expect(row).toHaveTextContent('₪6,000.00; saves ₪1,500.00 without it');
  expect(screen.getByRole('status', { name: /together/ })).toHaveTextContent(
    '₪1,500.00 if the loss at risk is refused',
  );
  unmount();
  list = { ...list, bought_back: 'exclude', carries: false };
  renderWithQuery(<YearEndList />);
  const strict = await screen.findByRole('row', { name: /Not counted/ });
  expect(strict).toHaveTextContent('₪6,000.00');
  expect(strict).not.toHaveTextContent('without it');
  expect(screen.getByRole('status', { name: /together/ })).toHaveTextContent(
    '₪7,000.00 is not counted.',
  );
});

test('the lots at a loss are a note: the newer need a proof, the oldest a part of the holding', async () => {
  const clean = { at_risk: 0, saving_without: 225 };
  const lots = { units: 4, loss: 900, saving: 225, oldest: false, ...clean };
  const held = { account_id: 1, fall: -50, reason: 'In profit as a whole' };
  list = {
    ...LIST,
    days_left: 0,
    late: true,
    lines: [],
    nothing: [
      { ...held, symbol: 'NEWER', lots },
      { ...held, symbol: 'OLDER', lots: { ...lots, oldest: true } },
    ],
  };
  renderWithQuery(<YearEndList />);
  await screen.findByText(/NEWER \(Bank\)/); // the accounts' names are another read
  const notes = screen.getAllByRole('listitem').map((x) => x.textContent);
  expect(notes[0]).toMatch(/NEWER \(Bank\): its newer 4 units .* only if you prove/);
  expect(notes[1]).toMatch(/OLDER \(Bank\): its oldest 4 units .* in the simulator\.$/);
  expect(notes.join()).not.toContain('bought again');
  expect(screen.getByText(/^No holding would lower 2026's tax by ₪100\.00/)).toBeInTheDocument();
  expect(screen.getByText(/^Today is 31 December\./)).toHaveTextContent('settle only in January');
});

test('lots bought again near today say so too', async () => {
  const lots = { units: 4, loss: 900, saving: 225, oldest: true, at_risk: 600, saving_without: 75 };
  list = { ...LIST, lines: [{ ...LINE, lots }], nothing: [] };
  const { unmount } = renderWithQuery(<YearEndList />);
  expect(await screen.findByRole('listitem')).toHaveTextContent(
    'Loss at risk: ₪600.00 was bought again near today; without it they save ₪75.00.',
  );
  unmount();
  list = { ...list, bought_back: 'exclude' };
  renderWithQuery(<YearEndList />);
  expect(await screen.findByRole('listitem')).toHaveTextContent(
    'Another ₪600.00 was bought again near today and is not counted.',
  );
});

test('a refusal is said at once, with no list', async () => {
  stubApi({
    '/api/ledger/year-end': () => jsonResponse({ detail: 'No Bank of Israel dollar rate' }, 422),
  });
  renderWithQuery(<YearEndList />);
  expect(await screen.findByRole('alert')).toHaveTextContent('No Bank of Israel dollar rate');
});

describe('the bank checks (DC1)', () => {
  let sent: unknown[] = [];
  beforeEach(() => {
    sent = [];
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] });
    stubApi({
      '/api/ledger/accounts': { body: [] },
      '/api/ledger/year-end': { body: { ...LIST, lines: [], nothing: [] } },
      '/api/marks': (_url, init) => {
        if (init?.method === 'PATCH') sent.push(JSON.parse(init.body as string));
        const kept = [{ id: 'bank 2025 fee', result: 'passed', note: '' }, ...sent];
        return Promise.resolve(jsonResponse(init?.method === 'PATCH' ? null : kept));
      },
    });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  test('in December, each year with ticks of its own', async () => {
    vi.setSystemTime(new Date('2026-12-05T12:00:00'));
    renderWithQuery(<YearEndList />);
    const list = await screen.findByRole('group', {
      name: "Check with your bank before this year's last sales",
    });
    const fee = within(list).getByRole('checkbox', { name: /^The fee Simulate sale shows/ });
    await waitFor(() => {
      expect(fee).toBeEnabled();
    });
    expect(fee).not.toBeChecked(); // 2025's tick is not this year's
    await userEvent.click(fee);
    expect(fee).toBeChecked();
    await waitFor(() => {
      expect(sent).toEqual([{ id: 'bank 2026 fee', result: 'passed' }]);
    });
  });

  test('on the phone the ticks are read, not set (PH3)', async () => {
    localStorage.setItem('chartlab.phone', '1');
    vi.setSystemTime(new Date('2026-12-05T12:00:00'));
    sent = [{ id: 'bank 2026 fee', result: 'passed', note: '' }]; // ticked on the computer
    renderWithQuery(<YearEndList />);
    const fee = await screen.findByRole('checkbox', { name: /^The fee Simulate sale shows/ });
    await waitFor(() => {
      expect(fee).toBeChecked();
    });
    for (const box of screen.getAllByRole('checkbox')) expect(box).toBeDisabled();
    localStorage.clear();
  });

  test('not in another month', async () => {
    vi.setSystemTime(new Date('2027-01-02T12:00:00'));
    renderWithQuery(<YearEndList />);
    await screen.findByText(/^No holding would lower/);
    expect(screen.queryByText(/Check with your bank/)).toBeNull();
  });
});

test('a fund of London has its own last day: its sale takes two business days (until 2027)', async () => {
  list = { ...LIST, slow: { symbols: ['CSPX.L'], safe_day: '2026-12-29', late: false } };
  const { unmount } = renderWithQuery(<YearEndList />);
  const days = await screen.findByText(/^9 days to 31 December/);
  expect(days).toHaveTextContent('Until 30/12/2026 it also settles inside the year');
  expect(days).toHaveTextContent('; CSPX.L only until 29/12/2026. No official text');
  unmount();
  list = { ...LIST, slow: { symbols: ['CSPX.L'], safe_day: '2026-12-29', late: true } };
  renderWithQuery(<YearEndList />);
  expect(await screen.findByText(/^9 days to 31 December/)).toHaveTextContent(
    'CSPX.L after 29/12/2026',
  );
});

test('the last day follows what the bank counts by (TX1)', async () => {
  const bank = (bank_year: 'trade' | 'settlement') => {
    const { portfolio } = useSettingsStore.getState();
    useSettingsStore.setState({ portfolio: { ...portfolio, bank_year } });
  };
  bank('settlement');
  list = { ...LIST, late: true };
  renderWithQuery(<YearEndList />);
  const days = await screen.findByText(/^9 days to 31 December/);
  expect(days).toHaveTextContent(
    'After 30/12/2026 it settles only in January, the year your bank reports it in.',
  );
  expect(days).not.toHaveTextContent('No official text');
  act(() => {
    bank('trade');
  });
  await waitFor(() => {
    expect(screen.getByText(/^9 days/)).toHaveTextContent('it is traded only in January.');
  });
});
