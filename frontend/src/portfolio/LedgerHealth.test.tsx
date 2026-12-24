import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerAccount, LedgerIssue } from '../api/ledger.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { LedgerHealth } from './LedgerHealth.tsx';
import { SHARES_ID } from './ledgerView.ts';

vi.mock('../store/settingsSync.ts', async (actual) => ({
  ...(await actual<typeof import('../store/settingsSync.ts')>()),
  savedNow: vi.fn(() => Promise.resolve()),
}));

const NAMED = new Map<number, LedgerAccount>([
  [1, { id: 1, name: 'Broker', currency: 'USD', kind: 'brokerage' }],
  [2, { id: 2, name: 'Fund', currency: 'ILS', kind: 'study_fund' }],
]);
const issue = (kind: LedgerIssue['kind'], rest: Partial<LedgerIssue>): LedgerIssue => ({
  kind,
  account_id: null,
  symbol: null,
  currency: null,
  day: null,
  ratio: null,
  ...rest,
});

const show = (issues: LedgerIssue[], checked: string | null) => {
  stubApi({ '/api/ledger/health': { body: { issues, checked } } });
  const onFix = vi.fn();
  renderWithQuery(<LedgerHealth accounts={NAMED} onFix={onFix} />);
  return onFix;
};

afterEach(() => {
  vi.unstubAllGlobals();
  useUiStore.setState(useUiStore.getInitialState());
});

describe('The ledger’s health (RM4)', () => {
  it('names each thing to fix and opens its fix', async () => {
    const user = userEvent.setup();
    const onFix = show(
      [
        issue('no_price', { symbol: 'ZZZ', currency: 'USD' }),
        issue('typed_price', { symbol: 'YYY', currency: 'ILS', day: '2026-01-05' }),
        issue('split', {
          account_id: 1,
          symbol: 'AAA',
          currency: 'USD',
          day: '2026-02-01',
          ratio: 4,
        }),
        issue('cash', { account_id: 1, currency: 'USD' }),
        issue('balance', { account_id: 2, currency: 'ILS', day: '2025-12-31' }),
      ],
      '2026-06-01',
    );
    const region = await screen.findByRole('region', { name: 'Ledger health' });
    const line = await within(region).findByText('Ledger health: 5 things to fix');
    expect(within(region).getByText(/^Splits as Yahoo had them/)).not.toBeVisible();
    await user.click(line);
    expect(within(region).getByText(/^Splits as Yahoo had them .* 01\/06\/2026\.$/)).toBeVisible();
    const [none, typed, split, cash, balance] = within(region).getAllByRole('listitem');
    expect(none).toHaveTextContent('ZZZ has no price: it counts at its cost.');
    expect(typed).toHaveTextContent('The price you typed for YYY is of');
    expect(split).toHaveTextContent(/Yahoo has a split of AAA, 4\.00 for 1 on .* that Broker does/);
    expect(cash).toHaveTextContent('Broker’s $ cash is below 0');
    expect(balance).toHaveTextContent('Fund’s last balance is of');
    const press = (name: string) => user.click(within(region).getByRole('button', { name }));
    await press('Type a price: ZZZ');
    expect(onFix).toHaveBeenLastCalledWith({ prices: 'ZZZ', currency: 'USD' });
    await press('Add split: AAA');
    expect(onFix).toHaveBeenLastCalledWith({
      account_id: 1,
      currency: 'USD',
      kind: 'split',
      symbol: 'AAA',
      day: '2026-02-01',
      ratio: 4,
    });
    await press('Add deposit: Broker');
    expect(onFix).toHaveBeenLastCalledWith({ account_id: 1, currency: 'USD', kind: 'deposit' });
    await press('Add balance: Fund');
    expect(onFix).toHaveBeenLastCalledWith({ account_id: 2, currency: 'ILS', kind: 'balance' });
  });

  it('opens the data quality of a symbol whose bars are old', async () => {
    const onFix = show([issue('stale_price', { symbol: 'AAA', day: '2026-01-26' })], null);
    await userEvent.click(await screen.findByRole('button', { name: 'Open data quality: AAA' }));
    expect(useChartStore.getState().symbol).toBe('AAA');
    expect(useUiStore.getState()).toMatchObject({ view: 'chart', sidebarTab: 'quality' });
    expect(onFix).not.toHaveBeenCalled();
    expect(screen.getByText(/the daily check, which has not run yet/)).toBeInTheDocument();
  });

  it('points to the employer’s shares whose units may not count a split (RM10)', async () => {
    const shares = document.createElement('section');
    shares.id = SHARES_ID;
    const scroll = vi.fn();
    shares.scrollIntoView = scroll;
    document.body.append(shares);
    show([issue('award_split', { symbol: 'ACME', day: '2026-02-01', ratio: 2 })], '2026-06-01');
    await userEvent.click(await screen.findByText('Ledger health: 1 thing to fix'));
    await userEvent.click(screen.getByRole('button', { name: 'Show the shares: ACME' }));
    expect(scroll).toHaveBeenCalled();
    expect(screen.getByText(/split of ACME, 2\.00 for 1 on .* employer’s shares/)).toBeVisible();
    shares.remove();
  });

  it('says so when there is nothing to fix', async () => {
    show([], '2026-06-01');
    expect(await screen.findByText('Ledger health: nothing to fix')).toBeInTheDocument();
    expect(screen.queryAllByRole('listitem')).toHaveLength(0);
  });
});
