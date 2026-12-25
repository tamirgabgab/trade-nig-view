import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { BACKTESTS_DEFAULTS, CALCULATIONS_DEFAULTS } from '../store/calcSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { BacktestsSettings } from './BacktestsSettings.tsx';
import { CalculationsSettings } from './CalculationsSettings.tsx';

beforeEach(() => {
  useSettingsStore.setState({
    calculations: CALCULATIONS_DEFAULTS,
    backtests: BACKTESTS_DEFAULTS,
  });
});

const commit = (label: string, value: string) => {
  const field = screen.getByLabelText(label);
  fireEvent.change(field, { target: { value } });
  fireEvent.blur(field);
};

describe('Settings › Calculations (DEF6)', () => {
  it('opens on today’s values and applies a change at once', async () => {
    render(<CalculationsSettings />);
    expect(screen.getByLabelText('Annualisation')).toHaveValue('measured');
    expect(screen.getByLabelText('Luck check draws')).toHaveValue('1000');
    await userEvent.selectOptions(screen.getByLabelText('Standard deviation'), 'population');
    commit('Risk-free rate, a year (%)', '4');
    commit('Held out (%)', '20');
    const c = useSettingsStore.getState().calculations;
    expect([c.sigma, c.risk_free_pct, c.holdout_pct]).toEqual(['population', 4, 20]);
  });

  it('pays the rate on idle cash at first, and holds the risk role’s fall (BT1)', async () => {
    render(<CalculationsSettings />);
    const paid = screen.getByRole('checkbox', { name: 'Idle cash earns this rate' });
    expect(screen.getByLabelText('Risk-free rate, a year (%)')).toHaveValue(2);
    expect(paid).toBeChecked();
    await userEvent.click(paid);
    commit("Cuts risk: fall against holding's (%)", '40');
    const c = useSettingsStore.getState().calculations;
    expect([c.cash_interest, c.risk_fall_pct]).toEqual([false, 40]);
    commit('Robustness check: Sharpe left (%)', '60');
    expect(useSettingsStore.getState().calculations.passport_keep_pct).toBe(60);
    commit("Cuts risk: fall against holding's (%)", '52.5'); // the backend takes a whole number
    expect(useSettingsStore.getState().calculations.risk_fall_pct).toBe(53);
  });

  it('keeps one to three VaR levels', async () => {
    render(<CalculationsSettings />);
    expect(screen.getByRole('checkbox', { name: '80.00%' })).toBeDisabled(); // three on
    await userEvent.click(screen.getByRole('checkbox', { name: '95.00%' }));
    await userEvent.click(screen.getByRole('checkbox', { name: '80.00%' }));
    expect(useSettingsStore.getState().calculations.var_levels).toEqual([0.8, 0.9, 0.99]);
    await userEvent.click(screen.getByRole('checkbox', { name: '80.00%' }));
    await userEvent.click(screen.getByRole('checkbox', { name: '90.00%' }));
    expect(screen.getByRole('checkbox', { name: '99.00%' })).toBeDisabled(); // the last one
  });
});

describe('Settings › Backtests (DEF6)', () => {
  it('opens on today’s costs and the start-up profile', async () => {
    render(<BacktestsSettings />);
    expect(screen.getByLabelText('Measured spread')).toHaveValue('quoted');
    expect(screen.getByLabelText('Profile at start-up')).toHaveValue('position');
    commit('Capital', '50000');
    commit('Slippage, bps', '2');
    await userEvent.selectOptions(screen.getByLabelText('Profile at start-up'), 'last');
    const b = useSettingsStore.getState().backtests;
    expect([b.capital, b.slippage_bps, b.profile]).toEqual([50_000, 2, 'last']);
  });

  it('a new strategy’s sizing: a share of the equity up to 100%', async () => {
    render(<BacktestsSettings />);
    await userEvent.selectOptions(screen.getByLabelText('Sizing'), 'risk');
    expect(useSettingsStore.getState().backtests.sizing).toMatchObject({ kind: 'risk', value: 1 });
  });
});
