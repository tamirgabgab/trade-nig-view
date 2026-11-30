import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { DEFAULT_COSTS } from '../api/backtest.ts';
import type { RulesStrategy } from '../api/strategies.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { LuckResults } from './LuckResults.tsx';
import { StrategyEvaluate } from './StrategyEvaluate.tsx';

const STRATEGY: RulesStrategy = {
  kind: 'rules',
  profile: 'position',
  description: '',
  indicators: [{ id: 'rsi', params: { length: 14 }, interval: null }],
  long: { entry: [], exit: [], entry_fill: 'next_open', exit_fill: 'next_open' },
  short: { entry: [], exit: [], entry_fill: 'next_open', exit_fill: 'next_open' },
  filters: [],
};

const NUMBERS = [
  {
    path: ['indicators', 0, 'params', 'length'],
    what: 'rsi[0] length',
    base: 14,
    integer: true,
    min: 1,
    max: 500,
  },
  {
    path: ['long', 'entry', 0, 0, 'right', 'value'],
    what: 'long.entry[0][0] right',
    base: 30,
    integer: false,
    min: null,
    max: null,
  },
  { path: ['max_trades'], what: 'max_trades', base: 10, integer: true, min: 1, max: 10000 },
];

describe('StrategyEvaluate', () => {
  beforeEach(() => {
    useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
    useStrategyStore.setState({
      profile: 'position',
      current: {
        source: 'saved',
        name: 'Dips',
        revision: 1,
        strategy: STRATEGY,
        range: { start: '2015-01-01', until: null },
      },
      settings: { ...DEFAULT_COSTS, cost_pct: 0.1 },
      sweep: null,
      walk: null,
      luck: null,
      resultsOpen: false,
    });
    stubApi({ '/api/evaluate/numbers': { body: NUMBERS } });
  });

  it('sweeps the first number from half to one and a half times it by default', async () => {
    const user = userEvent.setup();
    renderWithQuery(<StrategyEvaluate strategy={STRATEGY} />);
    expect(await screen.findByText(/^15 points\./)).toBeInTheDocument(); // 7 .. 21 by 1 (1.4 rounded)
    await user.click(screen.getByRole('button', { name: 'Sweep' }));
    const s = useStrategyStore.getState();
    expect(s.resultsOpen).toBe(true);
    expect(s.resultsTab).toBe('sweep');
    expect(s.sweep).toMatchObject({
      symbol: 'AAPL',
      interval: null, // the profile's own (no profiles here)
      strategy: STRATEGY,
      settings: { ...DEFAULT_COSTS, cost_pct: 0.1 },
      start: '2015-01-01',
      until: null,
      axes: [{ path: ['indicators', 0, 'params', 'length'], min: 7, max: 21, step: 1 }],
      metric: 'sharpe',
      name: 'Dips',
    });
  });

  it('moves a negative number from one and a half times it to half of it', async () => {
    const path = ['long', 'entry', 0, 0, 'right', 'value'];
    const below = { path, what: 'roc below', base: -20, integer: false, min: null, max: null };
    stubApi({ '/api/evaluate/numbers': { body: [below] } });
    const user = userEvent.setup();
    renderWithQuery(<StrategyEvaluate strategy={STRATEGY} />);
    expect(await screen.findByText(/^11 points\./)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Sweep' }));
    expect(useStrategyStore.getState().sweep?.axes).toEqual([
      { path, min: -30, max: -10, step: 2 },
    ]);
  });

  it('takes a second number, a metric and the windows, and caps the points', async () => {
    const user = userEvent.setup();
    renderWithQuery(<StrategyEvaluate strategy={STRATEGY} />);
    await screen.findByText(/^15 points\./);
    await user.selectOptions(screen.getByLabelText('Second number'), 'long,entry,0,0,right,value');
    // 30 by -50 .. +50 % in tenths: 15 to 45 by 3, 11 values: 165 points.
    expect(screen.getByText(/^165 points\./)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Walk-forward' })).toBeDisabled(); // 100 at most
    const steps = screen.getAllByLabelText('Step');
    await user.clear(steps[1] as HTMLElement);
    await user.type(steps[1] as HTMLElement, '10{Enter}');
    expect(screen.getByText(/^60 points\./)).toBeInTheDocument(); // 15 x 4 (15, 25, 35, 45)
    await user.selectOptions(screen.getByLabelText('Best by'), 'calmar');
    const years = screen.getByLabelText('In sample, years');
    await user.clear(years);
    await user.type(years, '5{Enter}');
    await user.click(screen.getByRole('checkbox', { name: 'Anchored' }));
    await user.click(screen.getByRole('button', { name: 'Walk-forward' }));
    expect(useStrategyStore.getState().walk).toMatchObject({
      axes: [
        { path: ['indicators', 0, 'params', 'length'] },
        { path: ['long', 'entry', 0, 0, 'right', 'value'], min: 15, max: 45, step: 10 },
      ],
      metric: 'calmar',
      in_sample_years: 5,
      out_of_sample_years: 1,
      anchored: true,
    });
    expect(useStrategyStore.getState().resultsTab).toBe('walk');
    await user.click(screen.getByRole('button', { name: 'Luck & skill' }));
    await waitFor(() => {
      expect(useStrategyStore.getState().resultsTab).toBe('luck');
    });
    expect(useStrategyStore.getState().luck).toMatchObject({ symbol: 'AAPL', strategy: STRATEGY });
    expect(useStrategyStore.getState().luck).not.toHaveProperty('axes');
  });

  it('runs a failed evaluation again when asked again (V5b-1)', async () => {
    let calls = 0;
    stubApi({
      '/api/evaluate/numbers': { body: NUMBERS },
      '/api/evaluate/luck': () => {
        calls += 1;
        return jsonResponse({ detail: 'Busy' }, 503);
      },
    });
    /** The results panel's Luck tab. */
    function Luck() {
      const luck = useStrategyStore((s) => s.luck);
      return luck === null ? null : <LuckResults query={luck} />;
    }
    const user = userEvent.setup();
    renderWithQuery(
      <>
        <StrategyEvaluate strategy={STRATEGY} />
        <Luck />
      </>,
    );
    await screen.findByText(/^15 points\./);
    await user.click(screen.getByRole('button', { name: 'Luck & skill' }));
    await waitFor(() => {
      expect(calls).toBe(1);
    });
    await user.click(screen.getByRole('button', { name: 'Luck & skill' }));
    await waitFor(() => {
      expect(calls).toBe(2);
    });
  });
});
