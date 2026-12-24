import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { EQUITY_SETTINGS_DEFAULTS } from '../store/equitySettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { EquitySettings } from './EquitySettings.tsx';

beforeEach(() => {
  localStorage.clear();
  useSettingsStore.setState(useSettingsStore.getInitialState());
});
const equity = () => useSettingsStore.getState().equity;

describe('Settings › Equity', () => {
  it('shows the app’s defaults and saves each field, whole numbers whole', async () => {
    const user = userEvent.setup();
    render(<EquitySettings />);
    const runs = screen.getByRole('spinbutton', { name: 'Equity worlds' });
    expect(runs).toHaveValue(1000);
    // Its two amounts are marked for Hide amounts (QW5), a count is not.
    expect(screen.getByRole('spinbutton', { name: 'Grant' })).toHaveAttribute('data-amount');
    expect(screen.getByRole('spinbutton', { name: 'Amount' })).toHaveAttribute('data-amount');
    expect(runs).not.toHaveAttribute('data-amount');
    await user.clear(runs);
    await user.type(runs, '250.6{Enter}');
    expect(equity().worlds.runs).toBe(251);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Vests' }), '12');
    expect(equity().rsu.vest_every).toBe(12);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Equity opens on' }), 'last');
    expect(equity().open_view).toBe('last');
    await user.click(
      screen.getByRole('checkbox', { name: 'A new Market plan adds the Equity sales' }),
    );
    expect(equity().add_to_market).toBe(true);
    const index = screen.getByRole('textbox', { name: 'Compared index' });
    await user.clear(index);
    await user.tab();
    // Empty is not a symbol: the field shows Settings' again.
    expect(index).toHaveValue('SPY');
    await user.clear(index);
    await user.type(index, 'qqq');
    await user.tab();
    expect(equity().index_symbol).toBe('QQQ');
  });

  it('offers the twelve months for the start (review of DEF9)', async () => {
    const user = userEvent.setup();
    render(<EquitySettings />);
    const month = screen.getByRole('combobox', { name: 'Start month' });
    expect(month.querySelectorAll('option')).toHaveLength(12);
    await user.selectOptions(month, '7');
    expect(equity().start_month).toBe(7);
  });

  it('turns the concentration line off and on', async () => {
    const user = userEvent.setup();
    render(<EquitySettings />);
    const line = screen.getByRole('checkbox', { name: 'Show the concentration line' });
    await user.click(line);
    expect(equity().concentration_pct).toBeNull();
    expect(screen.queryByRole('spinbutton', { name: 'Concentration line %' })).toBeNull();
    await user.click(line);
    expect(equity().concentration_pct).toBe(EQUITY_SETTINGS_DEFAULTS.concentration_pct);
  });
});
