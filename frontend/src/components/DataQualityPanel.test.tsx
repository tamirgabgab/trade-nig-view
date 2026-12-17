import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import { useChartStore } from '../store/chartStore.ts';
import { useRequestSpreadProfile } from '../api/spread.ts';
import { jsonResponse, renderWithQuery as render, stubApi } from '../test/render.tsx';
import { DataQualityPanel } from './DataQualityPanel.tsx';

const SERIES = (source: string) => ({
  series: '1m',
  source,
  bars: 390,
  first: Date.UTC(2026, 10, 24, 14, 30) / 1000,
  last: Date.UTC(2026, 10, 24, 20, 59) / 1000,
  covered_from: '2026-09-25',
  covered_to: '2026-11-24',
  fetched_at: Date.UTC(2026, 10, 24, 21, 30) / 1000,
  stale: false,
  window_days: source === 'yahoo' ? 30 : null,
  more_on_scroll: source === 'alpaca',
  open_days: null,
  unpriced_days: null,
});

beforeEach(() => {
  useChartStore.setState({ ...useChartStore.getInitialState(), symbol: 'AAPL' });
});

describe('DataQualityPanel', () => {
  it('lists the cached series and compares an Alpaca one with Yahoo on request', async () => {
    const user = userEvent.setup();
    let compared = 0;
    stubApi({
      '/api/data-quality': { body: { symbol: 'AAPL', series: [SERIES('alpaca')] } },
      '/api/data-quality/scoreboard': () => {
        compared += 1;
        return jsonResponse({
          symbol: 'AAPL',
          interval: '1m',
          common: 7700,
          only_alpaca: 12,
          only_yahoo: 3,
          close_bp_median: 0.41,
          close_bp_p99: 2.5,
          close_bp_max: 9.1,
          volume_ratio_median: 1.02,
        });
      },
    });
    render(<DataQualityPanel />);

    expect(await screen.findByText('Alpaca SIP')).toBeInTheDocument();
    expect(screen.getByText(/390 bars/)).toBeInTheDocument();
    expect(screen.getByText(/older bars load as the chart scrolls back/)).toBeInTheDocument();
    expect(compared).toBe(0); // Yahoo is asked only on request

    await user.click(screen.getByRole('button', { name: 'Compare with Yahoo' }));
    expect(await screen.findByText('0.41')).toBeInTheDocument();
    expect(screen.getByText('12 / 3')).toBeInTheDocument();
    expect(compared).toBe(1);
  });

  it('counts the open days with no bar of a daily series, and nothing elsewhere (AB4)', async () => {
    useChartStore.setState({ symbol: 'HRL-F4.TA' });
    stubApi({
      '/api/data-quality': {
        body: {
          symbol: 'HRL-F4.TA',
          series: [
            {
              ...SERIES('yahoo'),
              series: '1D',
              bars: 637,
              window_days: null,
              open_days: 1795,
              unpriced_days: 1158,
            },
            SERIES('yahoo'),
          ],
        },
      },
    });
    render(<DataQualityPanel />);
    const daily = (await screen.findByText('Daily')).closest('li');
    expect(daily).not.toBeNull();
    expect(
      within(daily as HTMLElement).getByText(
        '1,158 of 1,795 open days have no bar (no price, none carried over)',
      ),
    ).toBeInTheDocument();
    expect(screen.getAllByText(/open days have no bar/)).toHaveLength(1); // the 1m series has none
  });

  it('shows a daily series by its dates, with no clock time (V6-17)', async () => {
    stubApi({
      '/api/data-quality': {
        body: {
          symbol: 'AAPL',
          series: [
            {
              ...SERIES('yahoo'),
              series: '1D',
              first: Date.UTC(2001, 11, 24) / 1000,
              last: Date.UTC(2026, 10, 20) / 1000,
              window_days: null,
            },
          ],
        },
      },
    });
    render(<DataQualityPanel />);
    expect(await screen.findByText('390 bars, 24/12/2001 to 20/11/2026')).toBeInTheDocument();
  });

  it('asks Yahoo again when the comparison is clicked after a failure', async () => {
    const user = userEvent.setup();
    let calls = 0;
    stubApi({
      '/api/data-quality': { body: { symbol: 'AAPL', series: [SERIES('alpaca')] } },
      '/api/data-quality/scoreboard': () => {
        calls += 1;
        return jsonResponse({ detail: 'Yahoo rate limit' }, 503);
      },
    });
    render(<DataQualityPanel />);
    const button = await screen.findByRole('button', { name: 'Compare with Yahoo' });
    await user.click(button);
    await screen.findByText(/Yahoo rate limit/);
    await user.click(button);
    await vi.waitFor(() => {
      expect(calls).toBe(2);
    });
  });

  it('says the comparison needs Alpaca for a Yahoo series', async () => {
    stubApi({ '/api/data-quality': { body: { symbol: 'AAPL', series: [SERIES('yahoo')] } } });
    render(<DataQualityPanel />);
    expect(await screen.findByText(/the provider keeps ~30 days/)).toBeInTheDocument();
    expect(screen.getByText(/needs an Alpaca series/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Compare with Yahoo' })).not.toBeInTheDocument();
  });

  it('shows the spread by time of day of the recent sessions and by year', async () => {
    const cell = { n: 20, quoted_cents: 2.5, quoted_bps: 1.1, paid_cents: 1, paid_bps: 0.4 };
    stubApi({
      '/api/data-quality': { body: { symbol: 'AAPL', series: [SERIES('alpaca')] } },
      '/api/spread/profile': {
        body: {
          symbol: 'AAPL',
          span_s: 10,
          recent_days: 20,
          done: 40,
          planned: 1449,
          running: true,
          queued: false,
          error: null,
          by_slot: [
            { ...cell, slot: 300 },
            { ...cell, slot: 23_100 },
          ],
          by_year: [{ ...cell, year: 2016, paid_cents: null, paid_bps: null }],
        },
      },
    });
    render(<DataQualityPanel />);
    const byTime = await screen.findByRole('table', {
      name: 'Spread by time of day, recent sessions',
    });
    expect(screen.getByText(/40 of 1449 samples of 10 s/)).toHaveTextContent(/sampling$/);
    const rows = within(byTime).getAllByRole('row');
    expect(rows.map((r) => r.textContent)).toEqual([
      'New YorkQuoted cbpsPaid cbpsn',
      '09:352.501.101.000.4020',
      '15:552.501.101.000.4020',
    ]);
    const byYear = screen.getByRole('table', { name: 'Spread by year' });
    expect(within(byYear).getAllByRole('row')[1]).toHaveTextContent('20162.501.10——20');
  });

  it("shows a coin's spread by the UTC hour, from 2021", async () => {
    const cell = { n: 20, quoted_cents: 2.5, quoted_bps: 1.1, paid_cents: 1, paid_bps: 0.4 };
    stubApi({
      '/api/data-quality': { body: { symbol: 'BTC-USD', series: [SERIES('alpaca')] } },
      '/api/spread/profile': {
        body: {
          symbol: 'BTC-USD',
          span_s: 10,
          recent_days: 20,
          done: 40,
          planned: 984,
          running: false,
          queued: false,
          error: null,
          utc: true,
          by_slot: [
            { ...cell, slot: 0 },
            { ...cell, slot: 23 * 3600 },
          ],
          by_year: [],
        },
      },
    });
    render(<DataQualityPanel />);
    const byTime = await screen.findByRole('table', {
      name: 'Spread by time of day, recent sessions',
    });
    expect(screen.getByText(/40 of 984 samples/)).toHaveTextContent(
      'the last 20 UTC days and one a quarter since 2021',
    );
    expect(
      within(byTime)
        .getAllByRole('row')
        .map((r) => r.textContent),
    ).toEqual(['UTCQuoted cbpsPaid cbpsn', '00:002.501.101.000.4020', '23:002.501.101.000.4020']);
  });

  it('says how to sample the spread of a symbol not sampled yet, and follows a run once asked', async () => {
    const profile = (running: boolean, byYear: unknown[] = []) => ({
      symbol: 'AAPL',
      span_s: 10,
      recent_days: 20,
      done: byYear.length,
      planned: 1449,
      running,
      queued: false,
      error: null,
      by_slot: [],
      by_year: byYear,
    });
    stubApi({
      '/api/data-quality': { body: { symbol: 'AAPL', series: [] } },
      '/api/spread/profile': (_url, init) =>
        jsonResponse(init?.method === 'POST' ? profile(true) : profile(false)),
    });
    function Chart() {
      const [on, setOn] = useState(false);
      useRequestSpreadProfile('AAPL', on);
      return (
        <button
          type="button"
          onClick={() => {
            setOn(true);
          }}
        >
          SPR
        </button>
      );
    }
    render(
      <>
        <DataQualityPanel />
        <Chart />
      </>,
    );
    expect(await screen.findByText(/Turn on SPR on a chart to the second/)).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'SPR' }));
    expect(await screen.findByText(/0 of 1449 samples of 10 s .*, sampling$/)).toBeInTheDocument();
  });

  it('shows the years when none of the recent sessions is sampled yet', async () => {
    const cell = { n: 4, quoted_cents: 1.2, quoted_bps: 1.0, paid_cents: 0.5, paid_bps: 0.4 };
    stubApi({
      '/api/data-quality': { body: { symbol: 'AAPL', series: [] } },
      '/api/spread/profile': {
        body: {
          symbol: 'AAPL',
          span_s: 10,
          recent_days: 20,
          done: 4,
          planned: 1449,
          running: false,
          queued: false,
          error: null,
          by_slot: [],
          by_year: [{ ...cell, year: 2016 }],
        },
      },
    });
    render(<DataQualityPanel />);
    expect(await screen.findByRole('table', { name: 'Spread by year' })).toBeInTheDocument();
    expect(
      screen.queryByRole('table', { name: 'Spread by time of day, recent sessions' }),
    ).not.toBeInTheDocument();
  });
});

describe('Corporate actions in the Data quality tab', () => {
  it('lists the disagreements first, then the rest, and the other actions', async () => {
    stubApi({
      '/api/data-quality': { body: { symbol: 'AAPL', series: [] } },
      '/api/data-quality/actions': {
        body: {
          symbol: 'AAPL',
          start: '2016-01-01',
          end: '2026-11-27',
          rows: [
            { kind: 'dividend', alpaca_date: '2026-11-12', alpaca: 0.27, yahoo_date: '2026-11-12',
              yahoo: 0.27, status: 'match' },
            { kind: 'dividend', alpaca_date: '2026-08-11', alpaca: 0.26, yahoo_date: '2026-08-14',
              yahoo: 0.26, status: 'date' },
            { kind: 'split', alpaca_date: null, alpaca: null, yahoo_date: '2020-08-31', yahoo: 4,
              status: 'only_yahoo' },
          ], // prettier-ignore
          other: [{ type: 'name_changes', date: '2019-01-02', detail: 'old_symbol AAPL' }],
          disagreements: 2,
        },
      },
    });
    render(<DataQualityPanel />);
    expect(
      await screen.findByText(
        /disagree on 2 of 3 dividends and splits from 01\/01\/2016 to 27\/11\/2026/,
      ),
    ).toBeInTheDocument();
    const rows = within(screen.getByRole('table', { name: 'Dividends and splits' })).getAllByRole(
      'row',
    );
    expect(rows.slice(1).map((r) => r.textContent)).toEqual([
      '11/08/2026 / 14/08/2026dividend0.260.26Dates differ',
      '31/08/2020split—×4Only Yahoo',
      '12/11/2026dividend0.270.27Agree',
    ]);
    expect(screen.getByText('name changes')).toBeInTheDocument();
    expect(screen.getByText('old_symbol AAPL')).toBeInTheDocument();
  });

  it('shows nothing for a symbol without the check', async () => {
    stubApi({ '/api/data-quality': { body: { symbol: 'AAPL', series: [SERIES('alpaca')] } } });
    render(<DataQualityPanel />);
    await screen.findByText('Alpaca SIP');
    expect(screen.queryByRole('region', { name: 'Corporate actions' })).not.toBeInTheDocument();
  });
});
