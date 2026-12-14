import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { StudyResult } from '../api/eventResearch.ts';
import { eventOccurrences, eventSummary } from '../components/csvTables.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  jobRoutes,
  jsonResponse,
  renderWithQuery as render,
  stubApi,
  SYMBOLS,
} from '../test/render.tsx';
import { ResearchPage } from './ResearchPage.tsx';

// The Events tab (NT5, ADR 0168), on stubbed answers.

const horizon = (h: number, tooFew = false) => ({
  horizon: h,
  n: tooFew ? 3 : 40,
  too_few: tooFew,
  mean_net: tooFew ? null : 0.012345,
  mean_gross: tooFew ? null : 0.013,
  median_net: tooFew ? null : 0.01,
  quantiles: tooFew ? [] : [-0.05, -0.01, 0.01, 0.03, 0.07],
  hit_rate: tooFew ? null : 0.6,
  hit_ci: tooFew ? null : { low: 0.45, high: 0.73 },
  mean_ci: tooFew ? null : { low: 0.002, high: 0.023 },
  mfe: 0.04,
  mae: -0.03,
  baseline_n: 500,
  baseline_mean: 0.004,
  baseline_hit: 0.53,
  edge: tooFew ? null : 0.008345,
  edge_ci: tooFew ? null : { low: -0.001, high: 0.018 },
  dates: 38,
  p: tooFew ? null : 0.0312,
  q: tooFew ? null : 0.0624,
  significant: !tooFew,
  nw_t: 2.1,
  nw_p: 0.036,
  nw_n: 41,
  random_mean: 0.003,
  random_band: { low: -0.004, high: 0.01 },
  random_percentile: 97.5,
  years: [{ label: '2025', n: 20, mean_net: 0.02, hit_rate: 0.65 }],
  regimes: [{ label: 'Bull', n: 30, mean_net: 0.015, hit_rate: 0.62 }],
});

const result: StudyResult = {
  id: 'abc123',
  computed_at: '2026-12-14T10:00:00Z',
  request: {
    title: 'Mondays',
    set: { kind: 'symbols', symbols: ['SPY', 'QQQ'], watchlist: null },
    interval: '1D',
    filters: { indicators: [], groups: [] },
    window: { weekdays: [1], months: [], hours: [] },
    around: null,
    side: 'long',
    horizons: null,
    sweep: null,
    regime: true,
  },
  horizons: [1, 10],
  variants: [
    {
      value: null,
      horizons: [horizon(1, true), horizon(10)],
      symbols: [
        { symbol: 'SPY', horizons: [{ n: 2 }, { n: 20, mean_net: 0.01, hit_rate: 0.6, q: 0.1 }] },
        { symbol: 'QQQ', horizons: [{ n: 1 }, { n: 20, mean_net: 0.015, hit_rate: 0.6, q: 0.2 }] },
      ],
      path: [
        { bar: 1, mean: 0.001, low: -0.01, high: 0.012, baseline: 0.0005 },
        { bar: 2, mean: 0.003, low: -0.015, high: 0.02, baseline: 0.001 },
      ],
    },
  ],
  occurrences: [
    {
      symbol: 'SPY',
      time: 1765152000, // 2025-12-08, a Monday
      variant: 0,
      entry: 600.5,
      nets: [0.004, null],
      counted: [true, false],
      mfe: 0.01,
      mae: -0.002,
    },
  ],
  occurrences_total: 1,
  family: 2,
  fdr_q: 0.1,
  fdr_method: 'bh',
  minimum: 20,
  draws: 2000,
  block: 5,
  costs: 'Costs 0.05% a side',
  set_size: 3,
  studied: 2,
  left_out: [{ symbol: 'NOPE', reason: 'no bars' }],
  survivorship: 'Survivorship: these are the symbols as listed today.',
  events_pending: 0,
  tried: 4,
  watch_why: null,
};

function stub(answer: StudyResult = result) {
  const sent: { run?: unknown; watch?: unknown; save?: unknown } = {};
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    ...jobRoutes('/api/research/events', '/api/research/events/jobs', answer, (init) => {
      sent.run = JSON.parse(init?.body as string);
    }),
    '/api/research/events/saved': () =>
      jsonResponse([
        { name: 'mon', title: 'Mondays', computed_at: answer.computed_at, id: 'abc123' },
      ]),
    '/api/research/events/saved/mon': (_url, init) => {
      if (init?.method === 'PUT') sent.save = JSON.parse(init.body as string);
      return jsonResponse(
        init?.method === 'PUT'
          ? { name: 'mon', title: 'Mondays', computed_at: answer.computed_at, id: 'abc123' }
          : answer,
      );
    },
    '/api/research/events/watch': (_url, init) => {
      sent.watch = JSON.parse(init?.body as string);
      return jsonResponse({ id: 'w1' }, 201);
    },
  });
  return sent;
}

beforeEach(() => {
  useUiStore.setState({ view: 'research' });
});

async function openTab() {
  const user = userEvent.setup();
  render(<ResearchPage className={undefined} />);
  await user.click(await screen.findByRole('tab', { name: 'Events' }));
  return user;
}

describe('the Events tab', () => {
  it('runs Mondays on two symbols and shows every horizon, the path and the occurrences', async () => {
    const sent = stub();
    const user = await openTab();
    expect(screen.queryByRole('radiogroup', { name: 'Returns' })).not.toBeInTheDocument();
    await user.clear(screen.getByRole('textbox', { name: 'Symbols' }));
    await user.type(screen.getByRole('textbox', { name: 'Symbols' }), 'spy, qqq nope');
    await user.click(screen.getByRole('checkbox', { name: 'Mon' }));
    await user.click(screen.getByRole('button', { name: 'Run the study' }));

    expect(await screen.findByLabelText('The study')).toHaveTextContent('2 studied of 3');
    expect(sent.run).toMatchObject({
      set: { kind: 'symbols', symbols: ['SPY', 'QQQ', 'NOPE'] },
      interval: '1D',
      window: { weekdays: [1], months: [], hours: [] },
      around: null,
      side: 'long',
      horizons: null,
      sweep: null,
    });
    expect(screen.getByLabelText('The study')).toHaveTextContent('NOPE: no bars');
    expect(screen.getByLabelText('The study')).toHaveTextContent('BH q ≤ 0.100');

    const table = screen.getByRole('table', { name: 'Each horizon' });
    const [, one, ten] = within(table).getAllByRole('row');
    expect(one).toHaveTextContent('Too few: 3 of the 20 a horizon needs');
    expect(ten).toHaveTextContent('+1.23% (+0.20% to +2.30%)');
    expect(ten).toHaveTextContent('60.00% (45.00% to 73.00%)');
    expect(ten).toHaveTextContent('0.062 (significant)');
    expect(ten).toHaveTextContent('above 97.50% of them');

    expect(screen.getByRole('table', { name: 'By year and by regime' })).toHaveTextContent('Bull');
    expect(screen.getByRole('table', { name: 'Each symbol' })).toHaveTextContent('QQQ');
    expect(screen.getByRole('img', { name: /average net path/ })).toBeInTheDocument();
    const occurrences = screen.getByRole('region', { name: 'Occurrences' });
    expect(within(occurrences).getAllByRole('row')[1]).toHaveTextContent('+0.40%open');
  });

  it('opens the chart at an occurrence', async () => {
    stub();
    const user = await openTab();
    await user.click(screen.getByRole('checkbox', { name: 'Mon' }));
    await user.click(screen.getByRole('button', { name: 'Run the study' }));
    const occurrences = await screen.findByRole('region', { name: 'Occurrences' });
    await user.click(within(occurrences).getAllByRole('row')[1] as HTMLElement);
    expect(useChartStore.getState().symbol).toBe('SPY');
    expect(useChartDataStore.getState().focus).toMatchObject({ time: '2025-12-08', day: true });
    expect(useUiStore.getState().view).toBe('chart');
  });

  it('watches the study at the chosen horizon, and says why it cannot', async () => {
    const sent = stub();
    const user = await openTab();
    await user.click(screen.getByRole('checkbox', { name: 'Mon' }));
    await user.click(screen.getByRole('button', { name: 'Run the study' }));
    await user.click(await screen.findByRole('button', { name: 'Watch this' }));
    expect(sent.watch).toEqual({ id: 'abc123', variant: 0, horizon: 10 });

    await user.selectOptions(screen.getByRole('combobox', { name: 'Horizon' }), '1');
    expect(screen.getByRole('button', { name: 'Watch this' })).toBeDisabled();
    expect(screen.getByText(/Too few occurrences at 1 bar/)).toBeInTheDocument();
  });

  it('writes a count past a thousand with its separator', async () => {
    stub({
      ...result,
      variants: result.variants.map((v) => ({
        ...v,
        horizons: v.horizons.map((h) => ({ ...h, n: 1300, dates: 1300 })),
      })),
    });
    const user = await openTab();
    await user.click(screen.getByRole('checkbox', { name: 'Mon' }));
    await user.click(screen.getByRole('button', { name: 'Run the study' }));
    const table = await screen.findByRole('table', { name: 'Each horizon' });
    expect(within(table).getAllByRole('row')[2]).toHaveTextContent('1,300 on 1,300 dates');
  });

  it('turns Watch this off with the server’s reason', async () => {
    stub({ ...result, watch_why: 'Several symbols: save these symbols as a watchlist first.' });
    const user = await openTab();
    await user.click(screen.getByRole('checkbox', { name: 'Mon' }));
    await user.click(screen.getByRole('button', { name: 'Run the study' }));
    expect(await screen.findByRole('button', { name: 'Watch this' })).toBeDisabled();
    expect(screen.getByText(/save these symbols as a watchlist first/)).toBeInTheDocument();
  });

  it('saves a study by name and opens it back into the form', async () => {
    const sent = stub();
    const user = await openTab();
    await user.click(screen.getByRole('checkbox', { name: 'Mon' }));
    await user.click(screen.getByRole('button', { name: 'Run the study' }));
    await screen.findByLabelText('The study');
    await user.type(screen.getByRole('textbox', { name: 'Save as' }), 'mon');
    await user.click(screen.getByRole('button', { name: 'Save the study' }));
    expect(sent.save).toEqual({ id: 'abc123' });

    await user.click(screen.getByRole('checkbox', { name: 'Mon' })); // the form changed
    await user.selectOptions(await screen.findByRole('combobox', { name: 'Saved studies' }), 'mon');
    expect(await screen.findByRole('textbox', { name: 'Symbols' })).toHaveValue('SPY, QQQ');
    expect(screen.getByRole('checkbox', { name: 'Mon' })).toBeChecked();
    expect(screen.getByRole('textbox', { name: 'Title' })).toHaveValue('Mondays');
  });

  it('allows a window before an event only for one published in advance', async () => {
    stub();
    const user = await openTab();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Around an event' }), 'earnings');
    expect(screen.getByRole('spinbutton', { name: 'From bar' })).toHaveAttribute('min', '0');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Around an event' }), 'holiday');
    expect(screen.getByRole('spinbutton', { name: 'From bar' })).toHaveAttribute('min', '-20');
    expect(screen.getByText(/published in advance/)).toBeInTheDocument();
  });
});

describe('the Events tab, its edges', () => {
  it('drops a sweep whose row the groups no longer have', async () => {
    const sent = stub();
    const user = await openTab();
    await user.click(screen.getByRole('button', { name: 'Add group' }));
    await user.selectOptions(screen.getByRole('combobox', { name: 'Sweep' }), '0:0');
    await user.type(screen.getByRole('textbox', { name: 'Values' }), '1, 2');
    await user.click(screen.getByRole('button', { name: 'Remove group 1' }));
    await user.click(screen.getByRole('checkbox', { name: 'Mon' }));
    await user.click(screen.getByRole('button', { name: 'Run the study' }));
    await screen.findByLabelText('The study');
    expect(sent.run).toMatchObject({ sweep: null });
  });

  it('keeps a window after an event known only once it happens', async () => {
    const sent = stub();
    const user = await openTab();
    const kind = screen.getByRole('combobox', { name: 'Around an event' });
    await user.selectOptions(kind, 'earnings');
    expect(screen.getByRole('spinbutton', { name: 'To bar' })).toHaveAttribute('min', '0');
    await user.selectOptions(kind, 'holiday');
    const from = screen.getByRole('spinbutton', { name: 'From bar' });
    const to = screen.getByRole('spinbutton', { name: 'To bar' });
    await user.clear(from);
    await user.type(from, '-5{Enter}');
    await user.clear(to);
    await user.type(to, '-1{Enter}');
    await user.selectOptions(kind, 'earnings');
    await user.click(screen.getByRole('button', { name: 'Run the study' }));
    await screen.findByLabelText('The study');
    expect(sent.run).toMatchObject({ around: { kind: 'earnings', start: 0, end: 0 } });
  });

  it('writes an entry at its symbol’s tick and the path’s bars through format', async () => {
    const occurrence = result.occurrences[0];
    if (occurrence === undefined) throw new Error('no occurrence');
    stub({ ...result, occurrences: [{ ...occurrence, symbol: 'GBPUSD=X', entry: 1.234567 }] });
    const user = await openTab();
    await user.click(screen.getByRole('checkbox', { name: 'Mon' }));
    await user.click(screen.getByRole('button', { name: 'Run the study' }));
    const occurrences = await screen.findByRole('region', { name: 'Occurrences' });
    expect(within(occurrences).getAllByRole('row')[1]).toHaveTextContent('1.23457');
  });
});

describe('the event study CSV files', () => {
  it('writes a row per variant and horizon, and each occurrence at full precision', () => {
    const summary = eventSummary(result);
    expect(summary.rows).toHaveLength(2);
    const ten = summary.rows[1] ?? [];
    expect(ten[summary.headers.indexOf('mean_net')]).toBe(0.012345);
    expect(ten[summary.headers.indexOf('q95')]).toBe(0.07);
    expect(ten[summary.headers.indexOf('edge_ci_low')]).toBe(-0.001);

    const occ = eventOccurrences(result, () => 'America/New_York');
    expect(occ.headers).toEqual([
      'symbol',
      'time',
      'value',
      'entry',
      'net_1',
      'counted_1',
      'net_10',
      'counted_10',
      'mfe',
      'mae',
      'exchange_tz',
    ]);
    expect(occ.rows[0]).toEqual([
      'SPY',
      '2025-12-08',
      null,
      600.5,
      0.004,
      true,
      null,
      false,
      0.01,
      -0.002,
      'America/New_York',
    ]);
  });
});
