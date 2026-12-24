import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { FollowUpRecord, FollowUps, ShadowTrade } from '../api/followUps.ts';
import { PLAN_DEFAULTS } from '../store/notificationSettings.ts';
import { captureDownloads } from '../test/downloads.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { FollowUpsTab } from './FollowUpsTab.tsx';
import { setSymbolNames } from './symbolName.ts';

const TRADE: ShadowTrade = {
  id: 't1',
  alert_id: 'w1',
  title: 'Moving averages lined up',
  symbol: 'AAPL',
  kind: 'watcher',
  interval: '1D',
  extended: false,
  research: false,
  plan: { ...PLAN_DEFAULTS, stop: { kind: 'percent', value: 2 } },
  side: 'long',
  benchmark: 'SPY',
  fired_at: 1_765_000_000,
  fired_bar: 1_764_979_200,
  fired_price: null,
  seq: 4,
  state: 'open',
  entry_time: 1_765_065_600,
  entry_at: 1_765_065_600,
  entry: 231.2,
  entry_open: 231.2,
  split: 1,
  target_x: null,
  stop_x: -0.0202,
  target_price: null,
  stop_price: 226.576,
  commission: 0.0005,
  slippage: 0.0005,
  spread: 'assumed',
  spread_pct: 0.02,
  code: 'open',
  both: false,
  exit_time: null,
  exit_price: 236.1,
  last_time: 1_765_152_000,
  gross: 0.021194,
  net: 0.020194,
  r_gross: 1.05,
  r_net: 1.0,
  best: 0.0301,
  worst: -0.0082,
  dividend: 0,
  bench_return: 0.004,
  hold: null,
  signal_time: null,
  fired_while_open: 1,
  check_ins: [],
  note: null,
  decision_id: null,
  closed_at: null,
};
const CLOSED: ShadowTrade = {
  ...TRADE,
  id: 't0',
  state: 'closed',
  code: 'stop',
  both: true,
  exit_price: 226.0,
  net: -0.0234,
  fired_while_open: 0,
  decision_id: 'd9',
};
const FEW: FollowUpRecord = {
  alert_id: 'w1',
  title: 'Moving averages lined up',
  kind: 'watcher',
  n: 3,
  live: 1,
  fired_while_open: 1,
  too_few: true,
  minimum: 20,
  random_n: 0,
};
const SOME: FollowUpRecord = {
  ...FEW,
  alert_id: 'w2',
  title: 'Breakout',
  n: 25,
  too_few: false,
  mean_net: 0.0125,
  mean_ci: { low: -0.002, high: 0.027 },
  win_rate: 0.56,
  win_ci: { low: 0.37, high: 0.73 },
  hold: 0.004,
  random: 0.001,
  random_n: 2000,
  research: {
    study: 'RSI under 30 on AAPL',
    horizon: 10,
    side: 'long',
    n: 48,
    mean_net: 0.031,
    low: 0.028,
    high: 0.045,
    decayed: true,
  },
};

const posted: unknown[] = [];
function stub(body: FollowUps) {
  posted.length = 0;
  stubApi({
    '/api/follow-ups': () => jsonResponse(body),
    '/api/follow-ups/t1/decision': (_url, init) => {
      posted.push(JSON.parse(init?.body as string));
      return jsonResponse({ ...TRADE, decision_id: 'd1' });
    },
  });
}

describe('FollowUpsTab', () => {
  it('shows the open and closed trades and each record, too few or with its intervals', async () => {
    stub({ trades: [TRADE, CLOSED], records: [FEW, SOME] });
    renderWithQuery(<FollowUpsTab />);
    const open = await screen.findByRole('region', { name: 'Open' });
    expect(open).toHaveTextContent(
      /Entry 231\.20 · now 236\.10 · \+2\.12% gross, \+2\.02% net, \+1\.00 R/,
    );
    expect(within(open).getByText('+2.02%')).toHaveAttribute('data-dir', 'up');
    expect(
      within(open).getByText(/SPY \+0\.40% · best \+3\.01%, worst −0\.82% · stop 226\.58/),
    ).toBeVisible();
    expect(
      within(open).getByText(/spread assumed 0\.02% a side · 1 firing while open/),
    ).toBeVisible();
    const closed = screen.getByRole('region', { name: 'Closed' });
    expect(
      within(closed).getByText(/exit 226\.00 at the stop \(its bar touched both\)/),
    ).toBeVisible();
    expect(within(closed).getByText(/taken \(in the journal\)/)).toBeVisible();
    expect(within(closed).queryByRole('button', { name: /I took it/ })).toBeNull();
    const records = screen.getByRole('region', { name: 'Records' });
    expect(within(records).getByText(/Too few: 3 of the 20 closed trades/)).toBeVisible();
    expect(
      within(records).getByText(
        /Mean \+1\.25% net \(−0\.20% to \+2\.70%\) · won 56\.00% \(37\.00% to 73\.00%\)/,
      ),
    ).toBeVisible();
    expect(
      within(records).getByText(
        /Buy-and-hold over the same windows \+0\.40% · the random bar \+0\.10% \(2,000 draws\)/,
      ),
    ).toBeVisible();
    expect(
      within(records).getByText(
        /Against its study “RSI under 30 on AAPL”: \+3\.10% net \(\+2\.80% to \+4\.50%\) over 48 occurrences at 10 bars/,
      ),
    ).toBeVisible();
    expect(within(records).getByText(/The edge may have decayed/)).toBeVisible();
    expect(within(records).getAllByText(/Against its study/)).toHaveLength(1); // FEW has none
    expect(screen.queryByText(/comes with NT5/)).toBeNull();
    expect(document.body.textContent).not.toMatch(/\b(buy|sell)\b(?!-and-hold)/i);
  });

  it('I took it records a decision prefilled from the trade', async () => {
    stub({ trades: [TRADE], records: [FEW] });
    const user = userEvent.setup();
    renderWithQuery(<FollowUpsTab />);
    await user.click(await screen.findByRole('button', { name: /I took it: AAPL/ }));
    const form = screen.getByRole('region', { name: 'I took it: AAPL' });
    expect(within(form).getByLabelText('Entry')).toHaveValue(231.2);
    expect(within(form).getByLabelText('Stop')).toHaveValue(226.58);
    const record = within(form).getByRole('button', { name: 'Record as entered' });
    expect(record).toBeDisabled(); // no target, no probability yet
    await user.type(within(form).getByLabelText('Target'), '240');
    await user.type(within(form).getByLabelText('Your P(target before stop), %'), '60');
    await user.click(record);
    expect(posted).toMatchObject([
      {
        size: { symbol: 'AAPL', entry: 231.2, stop: 226.58, target: 240 },
        interval: '1D',
        adjusted: false,
        h: 10,
        entered: true,
        confidence: 60,
        units: null,
      },
    ]);
  });

  it('names the symbol and the benchmark by their short names (FL1)', async () => {
    setSymbolNames([
      { symbol: 'BTC-USD', display: 'BTC' },
      { symbol: '^GSPC', display: 'SPX' },
    ]);
    stub({ trades: [{ ...TRADE, symbol: 'BTC-USD', benchmark: '^GSPC' }], records: [] });
    const user = userEvent.setup();
    renderWithQuery(<FollowUpsTab />);
    const open = await screen.findByRole('region', { name: 'Open' });
    expect(within(open).getByText('BTC · Moving averages lined up · long')).toBeVisible();
    expect(within(open).getByText(/^SPX \+0\.40% · best/)).toBeVisible();
    await user.click(
      within(open).getByRole('button', { name: 'I took it: BTC Moving averages lined up' }),
    );
    expect(screen.getByRole('region', { name: 'I took it: BTC' })).toBeVisible();
  });

  it('downloads the trades and the records as CSV', async () => {
    stub({ trades: [TRADE, CLOSED], records: [SOME] });
    const user = userEvent.setup();
    const files = captureDownloads();
    renderWithQuery(<FollowUpsTab />);
    await user.click(await screen.findByRole('button', { name: 'Download CSV: follow-up trades' }));
    await user.click(screen.getByRole('button', { name: 'Download CSV: follow-up records' }));
    files.restore();
    const [trades, records] = [
      (await files.text(0)).split('\r\n'),
      (await files.text(1)).split('\r\n'),
    ];
    expect(trades[0]).toMatch(/^fired_at,entry_time,exit_time,symbol,title,/);
    expect(trades[1]).toContain(',0.020194,'); // full precision
    expect(records[0]).toMatch(/,mean_ci_low,mean_ci_high,win_ci_low,/);
    expect(records[1]).toMatch(/^Breakout,watcher,25,/);
    expect(records[0]).toMatch(/,study,study_mean_net,study_low,study_high,decayed$/);
    expect(records[1]).toMatch(/,RSI under 30 on AAPL,0\.031,0\.028,0\.045,true$/);
  });

  it('says when nothing is followed yet', async () => {
    stub({ trades: [], records: [] });
    renderWithQuery(<FollowUpsTab />);
    expect(await screen.findByText(/No open follow-up/)).toBeVisible();
    expect(screen.getByText('No follow-up has closed yet.')).toBeVisible();
  });
});
