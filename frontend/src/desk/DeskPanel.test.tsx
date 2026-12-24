import { fireEvent, screen, waitFor, within } from '@testing-library/react';

import { SizeCheckPanel } from '../components/SizeCheckPanel.tsx';
import { DEFAULT_STYLE, type Drawing } from '../drawings/types.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDeskStore } from '../store/deskStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { jsonResponse, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { PRICE_ALERT } from '../test/alertsBody.ts';
import { sizeBody } from '../test/sizeBody.ts';
import { DeskPanel } from './DeskPanel.tsx';
import { DESK_DEFAULTS } from './deskSettings.ts';

const T0 = 1_795_000_000;
const PLAN: Drawing = {
  id: 'p',
  type: 'trade_plan',
  points: [
    { time: T0, price: 100 },
    { time: T0 + 6000, price: 105 },
    { time: T0, price: 97.5 },
  ],
  style: DEFAULT_STYLE,
  props: {},
  locked: false,
  hidden: false,
  z: 0,
  created_at: '',
  updated_at: '',
};
const BARS = Array.from({ length: 30 }, (_, i) => ({ time: T0 + i * 300 }));
const LAST = BARS.at(-1)?.time;
const ROW = {
  symbol: 'AAPL',
  display: 'AAPL',
  side: 'long',
  state: 'triggered',
  candidate: true,
  level: 99.6,
  last: 100,
  last_time: T0,
  age_s: 20,
  distance_pct: 0,
  trigger_time: T0,
  trigger_price: 100,
  volume_low: false,
  relative_volume: 2,
  dollar_volume: 1e7,
  note: null,
};
const DIAGRAM = { n: 0, brier: null, brier_constant: null, bins: [] };
const GROUP = { decisions: 0, target: 0, stop: 0, neither: 0, not_filled: 0, open: 0, hit: null,
                low: null, high: null, mean_r: null }; // prettier-ignore
const EDGE = { firings: 80, hit: 0.5, low: 0.4, high: 0.6, neither: 0.1 };
const RUN = { symbol: 'AAPL', interval: '5m', entry: 100, stop: 97.5, target: 105,
              levels: {}, edge: EDGE, bar: LAST }; // prettier-ignore
const ODDS = { p: 0.2, why: null, origin_time: LAST ?? T0, beats_constant: true, brier: 0.2,
               brier_constant: 0.25 }; // prettier-ignore
const ODDS_RUN = { symbol: 'AAPL', interval: '5m', entry: 100, stop: 97.5, target: 105, h: 20,
                   bar: LAST, closesAt: 0, nextClosesAt: null, odds: ODDS }; // prettier-ignore

let sizes: Record<string, unknown>[] = [];
let decisions: unknown[] = [];
let exitsAsked: URLSearchParams[] = [];
let exits = { stop: 99.2, target: 101.6, refusals: [] as object[] };
let size = sizeBody();
let alerts: object[] = [];
let routes: Parameters<typeof stubApi>[0] = {};

beforeEach(() => {
  sizes = [];
  decisions = [];
  exitsAsked = [];
  exits = { stop: 99.2, target: 101.6, refusals: [] };
  size = sizeBody();
  alerts = [];
  useChartStore.setState({ symbol: 'AAPL', interval: '5m', adjusted: true });
  useReplayStore.setState({ mode: 'off', symbol: null, cursor: null });
  useChartDataStore.setState({ data: { bars: BARS, decimals: 2 } } as never);
  useDrawingStore.setState({ symbol: 'AAPL', drawings: [PLAN], selectedId: 'p' });
  useSettingsStore.setState({ desk: DESK_DEFAULTS });
  useSetupRun.setState({ runs: {}, odds: {}, setup: null });
  useDeskStore.setState({ scanUniverse: true });
  routes = {
    '/api/symbols': { body: SYMBOLS },
    '/api/accounts': { body: [] },
    '/api/day-entries': { body: [] },
    '/api/alerts': () => jsonResponse({ alerts, log: [], seq: 0, polled: [] }),
    '/api/news': { body: { symbol: 'AAPL', offered: true, since: null, bars: [], unusual: [],
                           moves: [], seen: null } }, // prettier-ignore
    '/api/earnings/AAPL': { body: { symbol: 'AAPL', report: null } },
    '/api/earnings/check': { body: { status: 'unknown', text: 'Earnings date unknown' } },
    '/api/scan/orb': {
      body: { as_of: T0 + 320, session_open: T0 - 3000, window_end: T0 + 9000, rows: [ROW],
              left_out: [], candidates: 1, no_data: 0, survivorship: '' }, // prettier-ignore
    },
    '/api/trade-plan/exits': (url) => {
      exitsAsked.push(url.searchParams);
      return jsonResponse({ ...exits, spread: { status: 'not_checked' }, range_high: 100.4,
                            range_low: 99.2, atr: null }); // prettier-ignore
    },
    '/api/trade-plan/size': (_url, init) => {
      sizes.push(JSON.parse(init?.body as string) as Record<string, unknown>);
      return jsonResponse(size);
    },
    '/api/journal': (_url, init) => {
      if (init?.method !== 'POST')
        return jsonResponse({ entries: [], user: DIAGRAM, paired_user: DIAGRAM, model: DIAGRAM,
                              broke: GROUP, kept: GROUP, skipped: GROUP }); // prettier-ignore
      decisions.push(JSON.parse(init.body as string));
      return jsonResponse({ time: 1, symbol: 'AAPL', entered: false, confidence: 60 });
    },
  };
  stubApi(routes);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const step = (title: string) => {
  const item = screen
    .getAllByRole('listitem')
    .find((li) => within(li).queryByRole('button', { name: new RegExp(`^${title}`) }) !== null);
  if (item === undefined) throw new Error(`no step ${title}`);
  return item;
};
const open = (title: string) => {
  fireEvent.click(within(step(title)).getByRole('button', { name: new RegExp(`^${title}`) }));
  return within(step(title)).getByRole('group', { name: title });
};
const typeP = (inside: HTMLElement) => {
  fireEvent.change(within(inside).getByLabelText(/Your P\(target before stop\)/), {
    target: { value: '60' },
  });
};

it('lists the pack’s steps, each with its state and why', async () => {
  useDrawingStore.setState({ drawings: [], selectedId: null });
  renderWithQuery(<DeskPanel />);
  expect(within(screen.getByRole('list', { name: 'Desk steps' })).getAllByRole('listitem')).toHaveLength(11); // prettier-ignore
  await waitFor(() => {
    expect(step('Scan')).toHaveTextContent('AAPL is in the scan: it matched the rule');
  });
  expect(step('Trigger')).toHaveTextContent(/Done.*not a buy/);
  expect(step('Exits')).toHaveTextContent('Missing');
  expect(step('Exits')).toHaveTextContent('Draw the plan first');
  expect(step('Record in the journal')).toHaveTextContent('Waits for the plan');
  // A hidden step is not listed.
  useSettingsStore.setState({ desk: { ...DESK_DEFAULTS, hidden: ['news', 'why'] } });
  await waitFor(() => {
    expect(screen.queryByRole('button', { name: /^Why card/ })).toBeNull();
  });
  expect(screen.getAllByRole('listitem')).toHaveLength(9);
});

it('draws the plan from the scan row and the exit rules’ answer', async () => {
  useChartStore.setState({ interval: '1D' });
  useDrawingStore.setState({ drawings: [], selectedId: null });
  renderWithQuery(<DeskPanel />);
  await waitFor(() => {
    expect(step('Trigger')).toHaveTextContent('Done');
  });
  const trigger = open('Trigger');
  expect(trigger).toHaveTextContent('last close 100.00, 20 s old');
  fireEvent.click(within(trigger).getByRole('button', { name: 'Draw the plan' }));
  await waitFor(() => {
    expect(useDrawingStore.getState().drawings).toHaveLength(1);
  });
  const [drawn] = useDrawingStore.getState().drawings;
  expect(drawn?.type).toBe('trade_plan');
  // The entry is the row's last close at its bar; the stop and the target are the endpoint's.
  expect(drawn?.points).toEqual([
    { time: T0, price: 100 },
    { time: T0 + 9000, price: 101.6 },
    { time: T0, price: 99.2 },
  ]);
  expect(useDrawingStore.getState().selectedId).toBe(drawn?.id);
  expect(useChartStore.getState().interval).toBe('5m');
  const asked = exitsAsked.find((q) => q.get('rule') === 'range_mid');
  expect(asked?.get('interval')).toBe('5m');
  expect(asked?.get('entry')).toBe('100');
  expect(asked?.get('time')).toBe(String(T0));
  expect(asked?.get('target_r')).toBe('2');
});

it('draws nothing when the exit rules refuse the plan, and says why', async () => {
  useDrawingStore.setState({ drawings: [], selectedId: null });
  exits = { stop: 99.2, target: 101.6, refusals: [{ code: 'no_range', reason: 'The range is still forming.', fix: 'Wait for it.' }] }; // prettier-ignore
  renderWithQuery(<DeskPanel />);
  await waitFor(() => {
    expect(step('Trigger')).toHaveTextContent('Done');
  });
  const trigger = open('Trigger');
  fireEvent.click(within(trigger).getByRole('button', { name: 'Draw the plan' }));
  expect(await within(trigger).findByRole('alert')).toHaveTextContent(
    'The range is still forming. Wait for it.',
  );
  expect(useDrawingStore.getState().drawings).toHaveLength(0);
});

it('asks for a History Run before a decision, and records a BLOCK only as skipped', async () => {
  size = sizeBody({
    check: { ...sizeBody().check, passed: false,
             reasons: [{ code: 'trades', block: true, text: 'Too many trades today', fix: '' }] }, // prettier-ignore
  });
  renderWithQuery(<DeskPanel />);
  await waitFor(() => {
    expect(step('Pre-trade check')).toHaveTextContent('Blocked');
  });
  expect(step('Pre-trade check')).toHaveTextContent('Too many trades today');
  const journal = open('Record in the journal');
  typeP(journal);
  const entered = within(journal).getByRole('button', { name: 'Record as entered' });
  const skipped = within(journal).getByRole('button', { name: 'Record as skipped' });
  expect(skipped).toBeDisabled();
  expect(skipped).toHaveAttribute('title', expect.stringMatching(/asks for a History Run/));
  // A History Run of this very drawing: the BLOCK still refuses "entered".
  useSetupRun.setState({ runs: { p: RUN as never } });
  await waitFor(() => {
    expect(skipped).toBeEnabled();
  });
  expect(entered).toBeDisabled();
  expect(entered).toHaveAttribute('title', expect.stringMatching(/only as skipped/));
  // With both conditions off the desk records as the tab does.
  useSettingsStore.setState({
    desk: { require_history: false, no_entered_on_block: false, hidden: [] },
  });
  await waitFor(() => {
    expect(entered).toBeEnabled();
  });
});

it('records the very decision the Check tab records', async () => {
  useSetupRun.setState({ runs: { p: RUN as never }, odds: { p: ODDS_RUN } });
  const record = async (inside: HTMLElement) => {
    const form = await within(inside).findByRole('region', { name: 'Record decision' });
    typeP(form);
    fireEvent.change(within(form).getByLabelText('Note'), { target: { value: 'same' } });
    await waitFor(() => {
      expect(within(form).getByRole('button', { name: 'Record as skipped' })).toBeEnabled();
    });
    fireEvent.click(within(form).getByRole('button', { name: 'Record as skipped' }));
    await within(form).findByRole('status');
  };
  const desk = renderWithQuery(<DeskPanel />);
  await record(open('Record in the journal'));
  desk.unmount();
  const tab = renderWithQuery(<SizeCheckPanel />);
  await record(tab.container);
  expect(decisions).toHaveLength(2);
  expect(decisions[0]).toEqual(decisions[1]);
  // The History Run and the Odds Run of this drawing and bar went with both.
  expect(decisions[0]).toMatchObject({ size: { edge: EDGE, odds_p: 0.2 }, odds: ODDS });
});

it('feeds nothing from a stale Odds Run: no probability to the check, no card of it', async () => {
  // The Run was of an earlier bar.
  useSetupRun.setState({ odds: { p: { ...ODDS_RUN, bar: BARS[3]?.time } } });
  renderWithQuery(<DeskPanel />);
  await waitFor(() => {
    expect(step('Calibrated odds and range')).toHaveTextContent('Stale');
  });
  expect(step('Calibrated odds and range')).toHaveTextContent('A new bar since the Odds Run');
  expect(step('Why card')).toHaveTextContent('Stale');
  await waitFor(() => {
    expect(sizes.length).toBeGreaterThan(0);
  });
  expect(sizes.every((s) => s['odds_p'] === null)).toBe(true);
  expect(open('Why card')).toHaveTextContent('needs an Odds Run on this drawing and this bar');
});

const priceAlert = (id: string, level: number, active = true) => ({
  id, symbol: 'AAPL', title: `AAPL ${id} ${String(level)}`, trigger: 'once', rule: { kind: 'price', direction: 'crossing',
  level }, active, fired: 0, fired_at: null, date: '2026-11-20', expired: false, disarmed: false,
  note: null }); // prettier-ignore

it('says the drawing moved from its alerts, and waits on a paused one', async () => {
  // the stop alone moved: the stop's alert is at a price the drawing no longer has
  alerts = [priceAlert('stop', 98), priceAlert('target', 105)];
  const { unmount } = renderWithQuery(<DeskPanel />);
  await waitFor(() => {
    expect(step('Alerts from the plan')).toHaveTextContent('Stale');
  });
  expect(step('Alerts from the plan')).toHaveTextContent('at other prices');
  unmount();
  // at the drawing's prices, but the stop's alert is paused: not armed, and nothing moved
  alerts = [priceAlert('stop', 97.5, false), priceAlert('target', 105)];
  renderWithQuery(<DeskPanel />);
  await waitFor(() => {
    expect(step('Alerts from the plan')).toHaveTextContent('Not every alert of the plan is armed');
  });
  expect(step('Alerts from the plan')).toHaveTextContent('Waiting');
});

it('is read only in a Bar Replay', async () => {
  useSetupRun.setState({ runs: { p: RUN as never } });
  useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: T0 + 3000 });
  renderWithQuery(<DeskPanel />);
  expect(screen.getByText(/Bar Replay: read only/)).toBeInTheDocument();
  expect(step('Scan')).toHaveTextContent('The scan is of today, not of the replay');
  await waitFor(() => {
    expect(step('Pre-trade check')).toHaveTextContent('PASS');
  });
  const check = open('Pre-trade check');
  const add = await within(check).findByRole('button', { name: 'Add to today’s entries' });
  expect(add).toBeDisabled();
  expect(add).toHaveAttribute('title', expect.stringMatching(/Bar Replay/));
  expect(step('Record in the journal')).toHaveTextContent(/Blocked.*Bar Replay/);
  const journal = open('Record in the journal');
  typeP(journal);
  expect(within(journal).getByRole('button', { name: 'Record as skipped' })).toBeDisabled();
});

// DT16's review (docs/DT_REVIEW.md).
const NO_VOL = { type: 'about:blank', title: 'Not enough history', status: 422,
                 detail: 'AAPL: no volatility at the entry yet', code: 'not_enough_history' }; // prettier-ignore

it('a failed History Run is said for its own drawing only; the kept Run still sizes', async () => {
  stubApi({ ...routes, '/api/setup-history': () => jsonResponse(NO_VOL, 422) });
  useSetupRun.setState({ runs: { p: RUN as never } });
  renderWithQuery(<DeskPanel />);
  const history = open('Setup history and session clock');
  fireEvent.click(within(history).getByRole('button', { name: /^Run$/ }));
  await waitFor(() => {
    expect(step('Setup history')).toHaveTextContent('no volatility at the entry yet');
  });
  // Check still sizes on the kept Run of this drawing, so the desk says so.
  expect(sizes.at(-1)?.['edge']).toEqual(EDGE);
  expect(step('Size and evidence')).not.toHaveTextContent('without a History Run');
  // The stop moves: the failure was of another request, so it is not shown any more.
  useDrawingStore.setState({
    drawings: [
      { ...PLAN, points: PLAN.points.map((p, i) => (i === 2 ? { time: T0, price: 97 } : p)) },
    ],
  });
  await waitFor(() => {
    expect(step('Setup history')).not.toHaveTextContent('no volatility');
  });
});

it('a dated price alert of your own is not one of the plan’s', async () => {
  alerts = [{ ...PRICE_ALERT, title: 'AAPL crossing up 120', date: '2026-12-10', expired: false,
               rule: { kind: 'price', direction: 'crossing_up', level: 120 } }]; // prettier-ignore
  let read = false;
  stubApi({
    ...routes,
    '/api/alerts': () => {
      read = true;
      return jsonResponse({ alerts, log: [], seq: 0, polled: [] });
    },
  });
  renderWithQuery(<DeskPanel />);
  await waitFor(() => {
    expect(read).toBe(true);
  });
  await new Promise((r) => setTimeout(r, 50));
  expect(step('Alerts from the plan')).toHaveTextContent('No alerts on this plan');
});

it('a refused exit says its fix, once punctuated', async () => {
  exits = { stop: 99.2, target: 101.6,
            refusals: [{ code: 'wrong_side_stop', reason: 'The stop is above the entry of a long plan.',
                         fix: 'Put the stop below the entry.' }] }; // prettier-ignore
  renderWithQuery(<DeskPanel />);
  await waitFor(() => {
    expect(step('Exits')).toHaveTextContent('Fix: Put the stop below the entry.');
  });
  expect(step('Exits')).not.toHaveTextContent('..');
});
