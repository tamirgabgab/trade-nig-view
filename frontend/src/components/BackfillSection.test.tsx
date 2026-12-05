import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { jsonResponse, renderWithQuery as render, stubApi } from '../test/render.tsx';
import { ActionsSummarySection } from './ActionsSummarySection.tsx';
import { BackfillSection } from './BackfillSection.tsx';

const depth = (covered_from: string, first: string | null, complete: boolean) => ({
  covered_from,
  first,
  source: 'alpaca',
  complete,
});

const ROWS = [
  {
    symbol: 'AAPL',
    display: 'AAPL',
    daily: { covered_from: '1970-01-01', first: '1980-12-12', source: 'yahoo', complete: true },
    intraday: {
      '1h': depth('2016-01-01', '2016-01-04', true),
      '5m': depth('2024-06-03', '2024-06-03', false),
      '1m': null,
    },
    marked: false,
    minute_bytes: 98_000_000,
    flow_marked: false,
    flow_done: 0,
    flow_bytes: 499_200,
    auctions: depth('2025-11-21', '2025-11-21', false),
    news: depth('2015-01-01', '2015-01-02', true),
    state: 'queued',
    error: null,
    error_series: null,
  },
  {
    symbol: '^GSPC',
    display: 'SPX',
    daily: null,
    intraday: {},
    marked: false,
    minute_bytes: null,
    flow_marked: false,
    flow_done: null,
    flow_bytes: null,
    auctions: null,
    news: null,
    state: 'error',
    error: 'Yahoo rate limit for ^GSPC',
    error_series: '1D',
  },
];

const status = (over: object = {}) => ({
  enabled: true,
  available: true,
  running: false,
  blocked: false,
  current: null,
  done_days: 1000,
  total_days: 4000,
  free_bytes: 58_200_000_000,
  flow_sessions: 20,
  rows: ROWS,
  ...over,
});

beforeEach(() => {
  useChartStore.setState({ ...useChartStore.getInitialState(), symbol: 'MSFT' });
});

describe('BackfillSection', () => {
  it('shows each symbol with its depth, state and last error', async () => {
    stubApi({ '/api/backfill': { body: status() } });
    render(<BackfillSection />);

    const table = await screen.findByRole('table', { name: 'Backfill by symbol' });
    const aapl = within(table).getByRole('row', { name: /AAPL/ });
    const index = within(table).getByRole('row', { name: /^SPX —/ });
    // Daily and 1h are complete (the year of the first bar); the auctions reached 2025 (the
    // newest year first); the news are complete from 2015; 5m reached 2024; 1m: nothing.
    expect(
      within(aapl)
        .getAllByRole('cell')
        .map((c) => c.textContent),
    ).toEqual(['1980', '2025…', '2015', '2016', '2024…', '—', '', '']); // the marks: boxes, no text
    expect(within(aapl).getByText('2015')).toHaveAttribute(
      'title',
      'Asked from 01/01/2015, first headline 02/01/2015, Alpaca SIP, complete',
    );
    expect(within(index).getAllByRole('cell')[1]).toHaveAttribute(
      'title',
      'None: not a US stock or ETF, or nothing downloaded yet',
    );
    expect(within(aapl).getByText('2016')).toHaveAttribute(
      'title',
      'Asked from 01/01/2016, first bar 04/01/2016, Alpaca SIP, complete',
    );
    expect(within(table).getByText('SPX 1D: Yahoo rate limit for ^GSPC')).toBeInTheDocument();
    // An index has no 1m history to mark.
    expect(within(index).queryByRole('checkbox')).not.toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent(
      'Not running: daily bars only. 25% of the intraday history since 2016 is here.',
    );
    expect(screen.getByText('58.20 GB free')).toBeInTheDocument();
  });

  it('starts and pauses the backfill', async () => {
    const user = userEvent.setup();
    const calls: string[] = [];
    stubApi({
      '/api/backfill': { body: status() },
      '/api/backfill/start': (url) => {
        calls.push(url.pathname);
        return jsonResponse(status({ running: true, current: { symbol: 'AAPL', series: '5m' } }));
      },
      '/api/backfill/pause': (url) => {
        calls.push(url.pathname);
        return jsonResponse(status());
      },
    });
    render(<BackfillSection />);

    await user.click(await screen.findByRole('button', { name: 'Start backfill' }));
    expect(await screen.findByRole('button', { name: 'Pause backfill' })).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Downloading AAPL 5m.');
    await user.click(screen.getByRole('button', { name: 'Pause backfill' }));
    expect(await screen.findByRole('button', { name: 'Start backfill' })).toBeInTheDocument();
    expect(calls).toEqual(['/api/backfill/start', '/api/backfill/pause']);
  });

  it('shows the disk estimate before a symbol is marked for 1m', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/backfill': { body: status() },
      '/api/backfill/minute': (_url, init) => {
        sent.push(JSON.parse(init?.body as string));
        return jsonResponse(status({ rows: [{ ...ROWS[0], marked: true }, ROWS[1]] }));
      },
    });
    render(<BackfillSection />);

    const box = await screen.findByRole('checkbox', { name: 'Backfill 1m bars of AAPL to 2016' });
    await user.click(box);
    const dialog = screen.getByRole('alertdialog', {
      name: 'Backfill the 1m bars of AAPL to 2016?',
    });
    expect(dialog).toHaveTextContent('About 98 MB on disk (58.20 GB free).');
    expect(sent).toEqual([]); // nothing is marked before the answer

    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    expect(box).not.toBeChecked();
    await user.click(box);
    await user.click(screen.getByRole('button', { name: 'Mark for 1m' }));
    expect(
      await screen.findByRole('checkbox', { name: 'Backfill 1m bars of AAPL to 2016' }),
    ).toBeChecked();
    expect(sent).toEqual([{ symbol: 'AAPL', marked: true }]);

    // Unmarking asks nothing.
    await user.click(screen.getByRole('checkbox', { name: 'Backfill 1m bars of AAPL to 2016' }));
    expect(sent).toEqual([
      { symbol: 'AAPL', marked: true },
      { symbol: 'AAPL', marked: false },
    ]);
  });

  it('shows what the order flow takes before a symbol is marked for it', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    const marked = { ...ROWS[0], flow_marked: true, flow_done: 3, flow_bytes: 424_320 };
    stubApi({
      '/api/backfill': { body: status() },
      '/api/backfill/flow': (_url, init) => {
        sent.push(JSON.parse(init?.body as string));
        return jsonResponse(status({ rows: [marked, ROWS[1]] }));
      },
    });
    render(<BackfillSection />);

    const name = 'Download the order flow of AAPL';
    const box = await screen.findByRole('checkbox', { name });
    // No provider has an index's trades and quotes: nothing to mark there.
    expect(screen.queryByRole('checkbox', { name: 'Download the order flow of SPX' })).toBeNull();
    await user.click(box);
    const dialog = screen.getByRole('alertdialog', { name: 'Download the order flow of AAPL?' });
    expect(dialog).toHaveTextContent('Its 20 most recent sessions, and each new one');
    expect(dialog).toHaveTextContent('About 0.50 MB on disk (58.20 GB free)');
    expect(dialog).toHaveTextContent('only sums a minute are stored, never the trades');
    expect(dialog).toHaveTextContent('an estimate, not measured');
    expect(sent).toEqual([]); // nothing is marked, and nothing downloads, before the answer

    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    expect(box).not.toBeChecked();
    await user.click(box);
    await user.click(screen.getByRole('button', { name: 'Mark for order flow' }));
    expect(await screen.findByRole('checkbox', { name })).toBeChecked();
    expect(sent).toEqual([{ symbol: 'AAPL', marked: true }]);
    // The sessions stored whole, of the twenty.
    expect(screen.getByRole('row', { name: /AAPL/ })).toHaveTextContent('3/20');

    await user.click(screen.getByRole('checkbox', { name })); // unmarking asks nothing
    expect(sent).toEqual([
      { symbol: 'AAPL', marked: true },
      { symbol: 'AAPL', marked: false },
    ]);
  });

  it('lets a mark be taken back from a symbol whose trades are no longer served', async () => {
    const orphan = { ...ROWS[0], flow_marked: true, flow_done: null, flow_bytes: null };
    const sent: unknown[] = [];
    stubApi({
      '/api/backfill': { body: status({ rows: [orphan, ROWS[1]] }) },
      '/api/backfill/flow': (_url, init) => {
        sent.push(JSON.parse(init?.body as string));
        return jsonResponse(status());
      },
    });
    render(<BackfillSection />);
    const box = await screen.findByRole('checkbox', { name: 'Download the order flow of AAPL' });
    expect(box).toBeChecked();
    await userEvent.setup().click(box);
    expect(sent).toEqual([{ symbol: 'AAPL', marked: false }]);
  });

  it('names a chunk of order flow as one', async () => {
    stubApi({ '/api/backfill': { body: status({ current: { symbol: 'AAPL', series: 'flow' } }) } });
    render(<BackfillSection />);
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Downloading the order flow of AAPL.',
    );
  });

  it.each(['auctions', 'news'])('names a year of %s as one', async (series) => {
    stubApi({
      '/api/backfill': { body: status({ current: { symbol: 'AAPL', series } }) },
    });
    render(<BackfillSection />);
    expect(await screen.findByRole('status')).toHaveTextContent(
      `Downloading the ${series} of AAPL.`,
    );
  });

  it('names a corporate-actions check as one, not as a download', async () => {
    stubApi({
      '/api/backfill': { body: status({ current: { symbol: 'AAPL', series: 'actions' } }) },
    });
    render(<BackfillSection />);
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Checking the corporate actions of AAPL.',
    );
    expect(screen.getByText(/A year and …: reached so far/)).toBeInTheDocument();
  });

  it('says why nothing downloads offline or without Alpaca', async () => {
    stubApi({ '/api/backfill': { body: status({ enabled: false, available: false }) } });
    const { unmount } = render(<BackfillSection />);
    expect(await screen.findByRole('status')).toHaveTextContent(
      'OFFLINE=1 serves fixtures only: nothing is downloaded.',
    );
    expect(screen.queryByRole('button', { name: 'Start backfill' })).not.toBeInTheDocument();
    unmount();

    stubApi({ '/api/backfill': { body: status({ available: false }) } });
    render(<BackfillSection />);
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Intraday bars back to 2016 need alpaca in DATA_PROVIDERS.',
    );
  });

  it('shows a refused start and charts a symbol on click', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/backfill': { body: status({ blocked: true, running: true }) },
      '/api/backfill/pause': {
        status: 422,
        body: { title: 'Unprocessable', status: 422, detail: 'No intraday backfill' },
      },
    });
    render(<BackfillSection />);
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Waiting: another backfill is running (scripts/backfill).',
    );
    await user.click(screen.getByRole('button', { name: 'Pause backfill' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('No intraday backfill');
    await user.click(screen.getByRole('button', { name: 'AAPL' }));
    expect(useChartStore.getState().symbol).toBe('AAPL');
  });
});

describe('ActionsSummarySection', () => {
  const row = (symbol: string, over: object = {}) => ({
    symbol,
    display: symbol,
    checked: '2026-11-30',
    dividends: 40,
    splits: 1,
    disagreements: 0,
    error: null,
    ...over,
  });

  it('lists every symbol, the disagreements and the failures first', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/data-quality/actions/all': {
        body: {
          enabled: true,
          rows: [
            row('AAPL'),
            row('MSFT', { checked: null, dividends: 0, splits: 0 }),
            row('JPM', { checked: null, error: 'Yahoo is paused after repeated failures' }),
            row('SPY', { disagreements: 2, splits: 0 }),
          ],
        },
      },
    });
    render(<ActionsSummarySection />);

    const table = await screen.findByRole('table', { name: 'Corporate actions by symbol' });
    const names = within(table)
      .getAllByRole('rowheader')
      .map((h) => within(h).getByRole('button').textContent);
    expect(names).toEqual(['SPY', 'JPM', 'AAPL', 'MSFT']);
    expect(
      screen.getByText(/2 of 4 US stocks and ETFs checked, 1 with a disagreement/),
    ).toBeInTheDocument();
    expect(within(table).getByRole('row', { name: /MSFT/ })).toHaveTextContent('not yet');
    expect(within(table).getByRole('row', { name: /JPM/ })).toHaveTextContent(
      'Yahoo is paused after repeated failures',
    );
    await user.click(within(table).getByRole('button', { name: 'SPY' }));
    expect(useChartStore.getState().symbol).toBe('SPY');
  });

  it('says so when nothing can be checked, and hides without US symbols', async () => {
    stubApi({
      '/api/data-quality/actions/all': {
        body: { enabled: false, rows: [row('AAPL', { checked: null })] },
      },
    });
    const { unmount } = render(<ActionsSummarySection />);
    expect(
      await screen.findByText(/the check needs alpaca and yahoo in DATA_PROVIDERS/),
    ).toBeInTheDocument();
    unmount();

    stubApi({ '/api/data-quality/actions/all': { body: { enabled: false, rows: [] } } });
    const { container } = render(<ActionsSummarySection />);
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(container).toBeEmptyDOMElement();
  });
});
