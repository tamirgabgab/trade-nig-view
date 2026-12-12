import { fireEvent, render, screen } from '@testing-library/react';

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
});
