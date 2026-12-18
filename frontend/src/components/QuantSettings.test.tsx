import { fireEvent, render, screen, within } from '@testing-library/react';

import { QUANT_DEFAULTS } from '../store/quantSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { QuantSettings } from './QuantSettings.tsx';

describe('Settings › Quant (QB1, QB2a, QB3, QB4)', () => {
  beforeEach(() => {
    useSettingsStore.setState({ quant: QUANT_DEFAULTS });
  });

  it('keeps a window whole and the portfolio choices as chosen', () => {
    render(<QuantSettings />);
    const window = screen.getByRole('spinbutton', { name: /^Covariance window/ });
    fireEvent.change(window, { target: { value: '100.5' } });
    fireEvent.keyDown(window, { key: 'Enter' });
    expect(useSettingsStore.getState().quant.cov_window).toBe(101);
    fireEvent.change(screen.getByLabelText('Covariance'), { target: { value: 'hybrid' } });
    fireEvent.change(screen.getByLabelText('Expected return'), { target: { value: 'sample' } });
    expect(useSettingsStore.getState().quant).toMatchObject({
      cov_estimator: 'hybrid',
      mean: 'sample',
    });
  });

  it("keeps the family's block whole and its FDR method as chosen (QB3)", () => {
    render(<QuantSettings />);
    const block = screen.getByRole('spinbutton', { name: /^Mean block/ });
    fireEvent.change(block, { target: { value: '10.6' } });
    fireEvent.keyDown(block, { key: 'Enter' });
    fireEvent.change(screen.getByLabelText('FDR method'), { target: { value: 'by' } });
    const q = screen.getByRole('spinbutton', { name: /^False discovery rate q/ });
    fireEvent.change(q, { target: { value: '0.2' } });
    fireEvent.keyDown(q, { key: 'Enter' });
    expect(useSettingsStore.getState().quant).toMatchObject({
      family_block_days: 11,
      fdr_method: 'by',
      fdr_q: 0.2,
    });
  });

  it("takes the research universe's first year whole (QB4)", () => {
    render(<QuantSettings />);
    const from = screen.getByRole('spinbutton', { name: /^Daily bars from/ });
    expect(from).toHaveValue(2016);
    fireEvent.change(from, { target: { value: '2019.6' } });
    fireEvent.keyDown(from, { key: 'Enter' });
    expect(useSettingsStore.getState().quant.research_from).toBe(2020);
  });

  it('moves the candidates with the board and keeps the board horizon tested (QB8)', () => {
    render(<QuantSettings />);
    const board = screen.getByRole('spinbutton', { name: /^Board size/ });
    fireEvent.change(board, { target: { value: '30' } });
    fireEvent.keyDown(board, { key: 'Enter' });
    expect(useSettingsStore.getState().quant).toMatchObject({
      ranking_candidates: 30,
      ranking_pool: 30,
    });
    const pool = screen.getByRole('spinbutton', { name: /^Candidates with odds/ });
    fireEvent.change(pool, { target: { value: '5' } });
    fireEvent.keyDown(pool, { key: 'Enter' });
    expect(useSettingsStore.getState().quant).toMatchObject({
      ranking_candidates: 5,
      ranking_pool: 5,
    });
    expect(screen.getByRole('checkbox', { name: '10 d' })).toBeDisabled();
  });

  it("sets the event study's horizons, its default and its minimum (NT5)", () => {
    render(<QuantSettings />);
    const horizons = screen.getByRole('group', { name: 'Event study horizons' });
    expect(within(horizons).getByRole('checkbox', { name: '10 bars' })).toBeDisabled(); // the default
    fireEvent.click(within(horizons).getByRole('checkbox', { name: '63 bars' }));
    fireEvent.click(within(horizons).getByRole('checkbox', { name: '1 bar' }));
    expect(useSettingsStore.getState().quant.event_horizons).toEqual([5, 10, 21, 63]);
    fireEvent.change(screen.getByLabelText('Default horizon'), { target: { value: '63' } });
    const least = screen.getByRole('spinbutton', { name: /^Occurrences at least/ });
    fireEvent.change(least, { target: { value: '30' } });
    fireEvent.keyDown(least, { key: 'Enter' });
    expect(useSettingsStore.getState().quant).toMatchObject({
      event_horizon: 63,
      event_minimum: 30,
    });
  });

  it('takes the calculations’ defaults; a range’s days and its history move together (DEF13)', () => {
    render(<QuantSettings />);
    const commit = (name: RegExp, value: string) => {
      const field = screen.getByRole('spinbutton', { name });
      fireEvent.change(field, { target: { value } });
      fireEvent.keyDown(field, { key: 'Enter' });
    };
    commit(/^A cell needs at least/, '60');
    commit(/^Turn of the month/, '2');
    commit(/^Marked under Holm p/, '0.01');
    commit(/^Significant factor from/, '2.5');
    commit(/^Conditions a candidate at most/, '4');
    commit(/^Calibration bins/, '20');
    commit(/^Range needs at least/, '252');
    expect(useSettingsStore.getState().quant).toMatchObject({
      seasonality_min_n: 60,
      seasonality_turn_days: 2,
      seasonality_alpha: 0.01,
      factor_t: 2.5,
      agent_max_atoms: 4,
      board_bins: 20,
      break_min_rows: 252,
    });
    commit(/^Range needs at least/, '500'); // above the history: the history follows
    expect(useSettingsStore.getState().quant).toMatchObject({
      break_min_rows: 500,
      break_history: 756,
    });
    commit(/^Range history/, '300');
    commit(/^Range needs at least/, '400');
    expect(useSettingsStore.getState().quant).toMatchObject({
      break_min_rows: 400,
      break_history: 400,
    });
    commit(/^Range history/, '252'); // under the days: the days follow
    expect(useSettingsStore.getState().quant).toMatchObject({
      break_min_rows: 252,
      break_history: 252,
    });
  });
});
