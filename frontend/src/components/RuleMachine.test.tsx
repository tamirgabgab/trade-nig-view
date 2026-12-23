import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Bar } from '../api/bars.ts';
import type { SeriesQuery } from '../api/indicators.ts';
import type { FollowedBody, MachineBody } from '../api/machine.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSchematicStore } from '../store/schematicStore.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { followedOf, MACHINE, machineOf } from '../test/machineBody.ts';
import { jobRoutes, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { SchematicPanel } from './SchematicPanel.tsx';
import { setSymbolNames } from './symbolName.ts';

const SERIES: SeriesQuery = {
  symbol: 'AAPL',
  interval: '1D',
  adjusted: true,
  transform: 'none',
  extended: false,
};
const DAYS = ['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18'];
const asked: MachineBody[] = [];
const measured: FollowedBody[] = [];

/** The Schematic tab on a watcher of the breakout machine; the chart's bars are `days`. */
function setUp({
  rule = {},
  more = {},
  days = [...DAYS, '2026-12-21'], // the last one forms: the machine has no state on it
  series = {},
  followed = followedOf(),
  jobs = {},
}: {
  rule?: object;
  more?: object;
  days?: (string | number)[];
  series?: Partial<SeriesQuery>;
  followed?: object;
  /** The routes of the job, when it does not end at once. */
  jobs?: Parameters<typeof stubApi>[0];
} = {}) {
  asked.length = 0;
  measured.length = 0;
  const alert = {
    ...PRICE_ALERT,
    id: 'm1',
    title: 'Steps',
    rule: { kind: 'watcher', interval: '1D', filters: { groups: [] }, machine: MACHINE, ...rule },
    ...more,
  };
  stubApi({
    '/api/alerts': { body: alertsBody(1, [], [alert]) },
    '/api/machine': (_url, init) => {
      asked.push(JSON.parse(init?.body as string) as MachineBody);
      return jsonResponse(machineOf(DAYS));
    },
    ...jobRoutes('/api/machine/followed', '/api/machine/followed/jobs', followed, (init) => {
      measured.push(JSON.parse(init?.body as string) as FollowedBody);
    }),
    ...jobs,
  });
  useSchematicStore.setState({ target: { kind: 'watcher', alertId: 'm1' } });
  useChartDataStore.setState({
    data: {
      bars: days.map((time) => ({ time })) as Bar[],
      decimals: 2,
      hasVolume: false,
      views: [],
      gaps: [],
      series: { ...SERIES, ...series },
    },
    hoverIndex: null,
  });
  renderWithQuery(<SchematicPanel />);
  return userEvent.setup();
}

beforeEach(() => {
  useReplayStore.setState(useReplayStore.getInitialState());
});

afterEach(() => {
  useSchematicStore.setState(useSchematicStore.getInitialState());
  vi.unstubAllGlobals();
});

const drawing = () => screen.findByRole('group', { name: 'State machine on AAPL' });
const here = async () =>
  (await drawing()).querySelector('[aria-current="true"]')?.getAttribute('data-state');
const counted = () => screen.findByText(/^Counted on AAPL/);
/** The chart moves to another symbol; null: its bars load. */
const chart = (symbol: string | null) => {
  act(() => {
    const { data } = useChartDataStore.getState();
    if (data === null) throw new Error('no chart');
    const series = symbol === null ? null : ({ ...SERIES, symbol } satisfies SeriesQuery);
    useChartDataStore.setState({ data: { ...data, series } });
  });
};

describe('a state machine in the Schematic tab (LK15)', () => {
  it('draws its states with the counts, where it stands, and each line in words', async () => {
    const user = setUp();
    await counted();
    expect(asked).toEqual([
      expect.objectContaining({
        symbol: 'AAPL',
        of: { kind: 'watcher', alert_id: 'm1' },
        to: { time: Date.UTC(2026, 11, 21) / 1000, interval: '1D' },
      }),
    ]);
    const box = within(await drawing());
    expect(box.getAllByRole('listitem')).toHaveLength(5);
    expect(await here()).toBe('2');
    expect(box.getByText('● entered now, 20 left')).toBeInTheDocument();
    expect(box.getByRole('button', { name: /^@top = / })).toHaveTextContent('190.00');
    expect(screen.getByText('Entered on this bar from Breakout, by row 1.')).toBeInTheDocument();
    // What is read on a line is its name; the whole sentence is its tooltip.
    const row = box.getByRole('button', { name: /^1 ?low <= @level ?145$/ });
    expect(row).toHaveAccessibleDescription(/^When low <= @level, to Pullback: 145 of the 161/);
    await user.click(row);
    expect(row).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByText(/145 of the 161 times it left Breakout/)).toBeInTheDocument();

    const often = screen.getByRole('table', { name: /How often each state was reached on AAPL/ });
    const cells = within(often)
      .getAllByRole('row')
      .map((r) => r.textContent);
    expect(cells[2]).toBe('Breakout16110.32%1.0020'); // 640 of the 6,200 known bars
    expect(cells[4]).toBe('Continuation745.81%5.005');
  });

  it('follows the crosshair; on the bar still forming it stands as the last closed one', async () => {
    setUp();
    await counted();
    const hover = (hoverIndex: number | null) => {
      act(() => {
        useChartDataStore.setState({ hoverIndex });
      });
    };
    hover(3);
    expect(await here()).toBe('1');
    expect(screen.getByText('● 1 bar, 19 left')).toBeInTheDocument();
    hover(0);
    expect(await here()).toBe('0');
    hover(5);
    expect(await here()).toBe('2');
    expect(asked).toHaveLength(1);
  });

  it('stands at the last closed bar of its own interval, and offers its bars', async () => {
    const hour = Date.UTC(2026, 11, 18, 15) / 1000;
    const user = setUp({ series: { interval: '1h' }, days: [hour, hour + 3600] });
    useChartStore.setState({ interval: '1h' });
    await counted();
    act(() => {
      useChartDataStore.setState({ hoverIndex: 0 });
    });
    expect(await here()).toBe('2');
    expect(asked[0]).not.toHaveProperty('start');
    await user.click(screen.getByRole('button', { name: 'Show 1D bars' }));
    expect(useChartStore.getState().interval).toBe('1D');
  });

  it('says why it cannot be read, its drawing still there', async () => {
    setUp();
    stubApi({
      '/api/alerts': { body: alertsBody(1, [], []) },
      '/api/machine': { status: 404, body: { detail: 'No such symbol' } },
    });
    expect(await screen.findByRole('alert')).toHaveTextContent('No such symbol');
    expect(within(await drawing()).getAllByRole('listitem')).toHaveLength(5);
  });
});

describe('what followed each state (LK15)', () => {
  const measure = () => screen.findByRole('button', { name: 'Measure what followed' });
  const table = () => screen.findByRole('table', { name: /^What followed each state on/ });

  it('is measured by the button, on the chart’s symbol, with the cases beside it', async () => {
    const user = setUp();
    await user.click(await measure());
    expect(
      within(await table())
        .getAllByRole('row')
        .map((r) => r.textContent),
    ).toEqual([
      'StateCasesMean netHit rateAll barsEdgeq',
      'Breakout150+12.00%55.00%+4.00%+8.00% (−1.00% to +20.00%)0.040 (significant)',
      'Pullback140+12.00%55.00%+4.00%+8.00% (−1.00% to +20.00%)0.040 (significant)',
      'Continuation12Too few: 20 are needed (Settings › Quant)',
    ]);
    expect(measured).toEqual([
      {
        symbol: 'AAPL',
        of: { kind: 'watcher', alert_id: 'm1' },
        replay: null,
        every: false,
        side: 'long',
      },
    ]);
    expect(screen.queryByRole('combobox', { name: 'Symbols' })).toBeNull(); // it watches one
    expect(screen.getByText(/^14 conditions tried on this set so far/)).toBeInTheDocument();
    await user.selectOptions(screen.getByRole('combobox', { name: 'After' }), '5 bars');
    expect(within(await table()).getAllByRole('row')[1]).toHaveTextContent('+6.00%');
  });

  it('takes the watcher’s side, and all of its symbols when it is asked to', async () => {
    const user = setUp({
      rule: { scope: { watchlist: 'Tech' } },
      more: { follow_up: { side: 'short' } },
      followed: followedOf({
        set_size: 8,
        studied: 7,
        left_out: [{ symbol: 'NEW', reason: 'no bars' }],
      }),
    });
    expect(await screen.findByRole('combobox', { name: 'Side' })).toHaveValue('short');
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Symbols' }),
      'All of the watchlist Tech',
    );
    await user.click(await measure());
    await table();
    expect(measured[0]).toMatchObject({ every: true, side: 'short' });
    expect(screen.getByText('Short on the watchlist Tech:')).toBeInTheDocument();
    expect(screen.getByText(/^Counted on the watchlist Tech/)).toBeInTheDocument();
    expect(screen.getByText(/7 of 8 symbols counted; left out NEW: no bars/)).toBeInTheDocument();
  });

  it('writes the symbols’ names, and measures the chart’s ticker (FL1)', async () => {
    setSymbolNames([
      { symbol: '^GSPC', display: 'SPX' },
      { symbol: 'GBPUSD=X', display: 'GBPUSD' },
    ]);
    const left_out = [{ symbol: 'GBPUSD=X', reason: 'no bars' }];
    const user = setUp({
      rule: { scope: { watchlist: 'Tech' } },
      series: { symbol: '^GSPC' },
      followed: followedOf({ set_size: 8, studied: 7, left_out }),
    });
    expect(await screen.findByRole('group', { name: 'State machine on SPX' })).toBeVisible();
    expect(await screen.findByText(/^SPX, 1D bars/)).toBeVisible();
    expect(screen.getByRole('table', { name: /state was reached on SPX$/ })).toBeVisible();
    expect(screen.getByRole('combobox', { name: 'Symbols' })).toHaveDisplayValue('SPX');
    await user.click(await measure());
    expect(await table()).toHaveAccessibleName('What followed each state on SPX');
    expect(screen.getByText('Long on SPX:')).toBeVisible();
    expect(screen.getByText(/left out GBPUSD: no bars/)).toBeVisible();
    expect(measured[0]).toMatchObject({ symbol: '^GSPC', every: false });
  });

  it('goes on while the chart moves to another symbol, and is kept when it is of them all', async () => {
    let state = 'running';
    const stopped: string[] = [];
    const job = () => jsonResponse({ id: 'job', state, done_pct: 10, left_seconds: null });
    const user = setUp({
      rule: { scope: { watchlist: 'Tech' } },
      jobs: {
        '/api/machine/followed': job,
        '/api/planner/jobs/job': (url, init) => {
          if (init?.method === 'DELETE') stopped.push(url.pathname);
          return job();
        },
      },
    });
    const symbols = await screen.findByRole('combobox', { name: 'Symbols' });
    await user.selectOptions(symbols, 'All of the watchlist Tech');
    await user.click(await measure());
    chart(null);
    chart('MSFT');
    expect(await screen.findByText(/^Counted on MSFT/)).toBeInTheDocument();
    state = 'done';
    expect(await table()).toHaveAccessibleName('What followed each state on the watchlist Tech');
    expect(stopped).toEqual([]);
    expect(symbols).toHaveValue('every');
  });

  it('says why it failed, on the symbol it was asked on alone', async () => {
    const refused = {
      title: 'Refused',
      status: 422,
      detail: 'No symbol of the set could be studied',
    };
    const user = setUp({ jobs: { '/api/machine/followed': { status: 422, body: refused } } });
    await user.click(await measure());
    expect(await screen.findByRole('alert')).toHaveTextContent(refused.detail);
    chart('MSFT');
    expect(await screen.findByText(/^Counted on MSFT/)).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('is not shown on another symbol, nor in a replay before its last bar', async () => {
    const user = setUp();
    await user.click(await measure());
    await table();
    const { data } = useChartDataStore.getState();
    if (data === null) throw new Error('no chart');
    act(() => {
      useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: 0 });
      useChartDataStore.setState({ data: { ...data, bars: data.bars.slice(0, 3) } });
    });
    await waitFor(() => {
      expect(asked.at(-1)?.replay).toEqual({ time: Date.UTC(2026, 11, 16) / 1000, interval: '1D' });
    });
    expect(screen.queryByRole('table', { name: /^What followed/ })).toBeNull();
    expect(screen.getByText(/^What was measured last is of another/)).toBeInTheDocument();
    await user.click(await measure());
    await table();
    expect(measured[1]?.replay).toEqual(asked.at(-1)?.replay);
    act(() => {
      useReplayStore.setState({ mode: 'off' });
    });
    chart('MSFT');
    expect(await screen.findByText(/^Counted on MSFT/)).toBeInTheDocument();
    expect(screen.queryByRole('table', { name: /^What followed/ })).toBeNull();
  });
});
