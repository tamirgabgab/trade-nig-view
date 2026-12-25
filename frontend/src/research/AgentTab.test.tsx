import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { AgentLog, AgentRun, Proposal } from '../api/researchAgent.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  jobRoutes,
  jsonResponse,
  renderWithQuery as render,
  stubApi,
  SYMBOLS,
} from '../test/render.tsx';
import { ResearchPage } from './ResearchPage.tsx';

// The Agent tab (NT7, ADR 0170), on stubbed answers.

const sample = (n: number, mean: number) => ({
  n,
  dates: n,
  mean_net: mean,
  mean_gross: mean + 0.001,
  median_net: mean,
  hit_rate: 0.6,
  hit_ci: { low: 0.5, high: 0.7 },
  edge: mean - 0.001,
  t: 2.5,
  mean_ci: { low: 0.001, high: 0.02 },
  edge_ci: { low: 0, high: 0.019 },
  p: 0.0123,
});

const family = {
  candidates: 1000,
  finalists: 20,
  tried: 3000,
  holdout_family: 60,
  holdout_runs: 3,
};

const evidence = {
  discovery: sample(120, 0.012),
  holdout: sample(40, 0.009),
  double_cost_net: 0.007,
  folds: 5,
  folds_positive: 4,
  years: [{ label: '2025', n: 40, mean_net: 0.008, hit_rate: 0.6 }],
  regimes: [{ label: 'Bull', n: 30, mean_net: 0.01, hit_rate: 0.62 }],
  symbols: 4,
  symbols_positive: 0.75,
  q: 0.0456,
  stepm: true,
  spa_p: 0.031,
  dsr: 0.962,
  follow_up: { trades: 12, wins: 8, mean_net: 0.006, best: 0.04, worst: -0.02, total: 0.072 },
  survived: true,
  why_not: null,
};

const proposal = (over: Partial<Proposal> = {}): Proposal => ({
  id: 'p1',
  run: 'r1',
  created: '2026-12-14T10:00:00Z',
  title: 'RSI(14) below 30',
  expression: 'rsi(14) < 30',
  filters: { indicators: [], groups: [] },
  set: { kind: 'watchlist', watchlist: 'Main', symbols: [] },
  side: 'long',
  horizon: 10,
  holdout_from: 1735689600, // 2025-01-01
  evidence,
  family,
  luck: ['Chosen as the best of 1,000 candidates.'],
  state: 'proposed',
  ...over,
  flagged: over.flagged ?? false,
});

const run: AgentRun = {
  id: 'r1',
  started: '2026-12-14T10:00:00Z',
  finished: '2026-12-14T10:01:00Z',
  nightly: false,
  chat: false,
  request: {
    set: { kind: 'universe', symbols: [] },
    side: 'long',
    goal: '',
    qb8: false,
    templates: ['level'],
  },
  horizon: 10,
  holdout_pct: 30,
  holdout_from: 1735689600,
  seeded: 'The templates asked: An output against a level',
  family,
  proposals: ['p1'],
  finalists: [
    {
      title: 'Price above SMA(50)',
      expression: 'close > sma(50)',
      evidence: { ...evidence, survived: false, why_not: 'q 0.400 above 0.100' },
    },
  ],
  set_size: 5,
  studied: 4,
  notes: ['NOPE: no bars'],
  survivorship: 'Survivorship: these are the symbols as listed today.',
};

function stub(log: AgentLog = { runs: [], proposals: [proposal()] }) {
  const sent: { run?: unknown; decide?: unknown; tested?: true } = {};
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/watchlists': { body: [{ name: 'Main', symbols: ['AAPL', 'MSFT'] }] },
    ...jobRoutes('/api/research/agent', '/api/research/agent/jobs', run, (init) => {
      sent.run = JSON.parse(init?.body as string);
    }),
    '/api/research/agent/log': { body: log },
    '/api/research/agent/proposals/p1': (_url, init) => {
      sent.decide = JSON.parse(init?.body as string);
      return jsonResponse({ ...proposal(), state: 'approved', watcher: 'w1' });
    },
    '/api/research/agent/proposals/p1/test': () => {
      sent.tested = true;
      return jsonResponse({ ...proposal(), tested: 'research_p1' });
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
  await user.click(await screen.findByRole('tab', { name: 'Agent' }));
  return user;
}

describe('the Agent tab', () => {
  it('runs the agent on symbols with the templates asked and shows the run', async () => {
    const sent = stub({ runs: [], proposals: [] });
    const user = await openTab();
    expect(screen.getByText(/No proposal to show/)).toBeInTheDocument();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Set' }), 'Symbols');
    await user.clear(screen.getByRole('textbox', { name: 'Symbols' }));
    await user.type(screen.getByRole('textbox', { name: 'Symbols' }), 'aapl, msft');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Side' }), 'short');
    await user.click(screen.getByRole('checkbox', { name: 'A cross' }));
    await user.click(screen.getByRole('checkbox', { name: /QB8/ }));
    await user.type(screen.getByRole('textbox', { name: /Goal for Claude/ }), ' mean reversion ');
    await user.click(screen.getByRole('button', { name: 'Run the agent' }));

    const facts = await screen.findByLabelText('The run');
    expect(sent.run).toEqual({
      set: { kind: 'symbols', symbols: ['AAPL', 'MSFT'] },
      side: 'short',
      horizon: null,
      budget: null,
      goal: 'mean reversion',
      qb8: true,
      templates: ['level', 'versus', 'zscore', 'trend', 'time'],
    });
    expect(facts).toHaveTextContent('4 studied of 5');
    expect(facts).toHaveTextContent('1,000 in this run, 20 to the holdout, 3,000 ever tried');
    expect(facts).toHaveTextContent('3 runs looked at it');
    expect(facts).toHaveTextContent('kept since the first run, then 30% of the bars');
    expect(facts).toHaveTextContent('NOPE: no bars');
    const finalists = screen.getByRole('table', { name: 'The other finalists' });
    expect(within(finalists).getAllByRole('row')[1]).toHaveTextContent('q 0.400 above 0.100');
  });

  it('turns Run off with no template and no QB8', async () => {
    stub();
    const user = await openTab();
    for (const name of [
      'An output against a level',
      'An output against an output',
      'A cross',
      'A z-score',
      'Rising or falling',
      'The time (weekday, month)',
    ])
      await user.click(screen.getByRole('checkbox', { name }));
    expect(screen.getByRole('button', { name: 'Run the agent' })).toBeDisabled();
  });

  it('shows a proposal with its discovery and holdout side by side, and approves it', async () => {
    const sent = stub();
    const user = await openTab();
    const card = await screen.findByRole('article', { name: 'Proposal: RSI(14) below 30' });
    expect(card).toHaveTextContent('rsi(14) < 30');
    const table = within(card).getByRole('table', { name: 'Discovery and holdout' });
    expect(within(table).getAllByRole('row')[0]).toHaveTextContent('Holdout (from 01/01/2025)');
    expect(within(table).getAllByRole('row')[2]).toHaveTextContent(
      'Mean net+1.20%+0.90% (+0.10% to +2.00%)',
    );
    const tests = within(card).getByLabelText('The tests');
    expect(tests).toHaveTextContent('q 0.046 (BH over 60 candidates), StepM keeps it');
    expect(tests).toHaveTextContent('Deflated Sharpe 0.962');
    expect(tests).toHaveTextContent('Mean net +0.70% with every cost twice');
    expect(tests).toHaveTextContent('4 of 5 purged discovery folds positive');
    expect(tests).toHaveTextContent('12 trades, 8 won');
    expect(tests).toHaveTextContent('1,000 candidates in its run');
    expect(card).toHaveTextContent('Chosen as the best of 1,000 candidates.');

    await user.click(within(card).getByRole('button', { name: 'Approve' }));
    expect(sent.decide).toEqual({ state: 'approved' });
    await vi.waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe(
        'Created watcher: Agent: RSI(14) below 30, with a 10 bars follow-up',
      );
    });
  });

  it('dismisses with a reason, and tests a proposal as a strategy (BT4)', async () => {
    const sent = stub();
    const user = await openTab();
    const card = within(await screen.findByRole('article', { name: 'Proposal: RSI(14) below 30' }));
    await user.click(card.getByRole('button', { name: 'Test as a strategy' }));
    await vi.waitFor(() => {
      expect(sent.tested).toBe(true);
    });
    await user.click(card.getByRole('button', { name: 'Dismiss' }));
    const dismiss = screen.getByRole('button', { name: 'Dismiss the proposal' });
    expect(dismiss).toBeDisabled();
    await user.type(screen.getByLabelText(/^Why, in your words/), '  too few trades ');
    await user.click(dismiss);
    expect(sent.decide).toEqual({ state: 'dismissed', reason: 'too few trades' });
    await vi.waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });
  });

  it('offers the test on an approved proposal, and the board once it is there (BT4)', async () => {
    stub({
      runs: [run],
      proposals: [
        proposal({ id: 'p2', title: 'Watched', state: 'approved', flagged: true }),
        proposal({ id: 'p3', title: 'Walked', tested: 'research_p3' }),
      ],
    });
    const user = await openTab();
    const watched = within(await screen.findByRole('article', { name: 'Proposal: Watched' }));
    expect(watched.getByRole('button', { name: 'Test as a strategy' })).toBeEnabled();
    expect(watched.queryByRole('button', { name: 'Dismiss' })).not.toBeInTheDocument();
    const walked = within(screen.getByRole('article', { name: 'Proposal: Walked' }));
    expect(walked.queryByRole('button', { name: 'Test as a strategy' })).not.toBeInTheDocument();
    await user.click(walked.getByRole('button', { name: 'Open the Position leaderboard' }));
    expect(useUiStore.getState().view).toBe('chart');
    expect(useProfileStore.getState().profile).toBe('position');
  });

  it('hides decided proposals unless asked, and keeps a flagged one in sight', async () => {
    stub({
      runs: [run],
      proposals: [
        proposal({ id: 'p2', title: 'Dismissed one', state: 'dismissed' }),
        proposal({ id: 'p3', title: 'Decayed one', state: 'approved', flagged: true }),
      ],
    });
    const user = await openTab();
    const flagged = await screen.findByRole('article', { name: 'Proposal: Decayed one' });
    expect(within(flagged).getByRole('note')).toHaveTextContent('Flagged for review');
    expect(within(flagged).queryByRole('button', { name: 'Approve' })).not.toBeInTheDocument();
    expect(screen.queryByRole('article', { name: 'Proposal: Dismissed one' })).toBeNull();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Show' }), 'all');
    expect(screen.getByRole('article', { name: 'Proposal: Dismissed one' })).toHaveTextContent(
      'Dismissed (still counted)',
    );
    expect(screen.getByLabelText('The run')).toHaveTextContent('4 studied of 5'); // the log's last run
  });

  it('shows the newest run after a run that failed, not the last one that finished', async () => {
    let starts = 0;
    let failed = false;
    const failedRun: AgentRun = {
      ...run,
      id: 'r2',
      started: '2026-12-14T11:00:00Z',
      family: null,
      finalists: [],
      notes: [],
      error: 'No symbol of the set could be read',
    };
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/watchlists': { body: [] },
      '/api/research/agent': () => {
        starts += 1;
        return jsonResponse({
          id: `job${starts}`,
          state: 'done',
          done_pct: 100,
          left_seconds: null,
        });
      },
      '/api/research/agent/jobs/job1': { body: run },
      '/api/research/agent/jobs/job2': () => {
        failed = true;
        return jsonResponse({ title: 'Failed', status: 422, detail: failedRun.error }, 422);
      },
      '/api/research/agent/log': () =>
        jsonResponse({ runs: failed ? [failedRun, run] : [run], proposals: [] }),
    });
    const user = await openTab();
    await user.click(screen.getByRole('button', { name: 'Run the agent' }));
    expect(await screen.findByLabelText('The run')).toHaveTextContent('4 studied of 5');
    await user.click(screen.getByRole('button', { name: 'Run the agent' }));
    await vi.waitFor(() => {
      expect(screen.getAllByRole('alert')[0]).toHaveTextContent('No symbol of the set');
    });
    await vi.waitFor(() => {
      expect(screen.getByLabelText('The run')).not.toHaveTextContent('4 studied of 5');
    });
  });
});
