import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useSettingsStore } from '../store/settingsStore.ts';
import { PortfolioSettings } from './PortfolioSettings.tsx';

const portfolio = () => useSettingsStore.getState().portfolio;

afterEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

test('each rule has its switch, the three that matter on at first, and Telegram off (RM4)', async () => {
  const user = userEvent.setup();
  render(<PortfolioSettings />);
  const on = screen.getAllByRole('checkbox', { checked: true });
  expect(on.map((box) => box.closest('label')?.textContent)).toEqual([
    'Largest holding',
    'US assets',
    'Ledger health',
  ]);
  await user.click(screen.getByRole('checkbox', { name: 'Largest sector' }));
  await user.click(screen.getByRole('checkbox', { name: 'Largest holding' }));
  expect(portfolio().guard_rules).toEqual(['sector', 'us_assets', 'health']);
  expect(portfolio().guard_telegram).toBe(false);
  await user.click(screen.getByRole('checkbox', { name: 'Telegram too' }));
  expect(portfolio().guard_telegram).toBe(true);
});

test('a part of a month or of a day is kept whole, as the server takes them (RM9)', async () => {
  const user = userEvent.setup();
  render(<PortfolioSettings />);
  const months = screen.getByRole('spinbutton', { name: 'Review a thesis after' });
  await user.clear(months);
  await user.type(months, '5.6{Enter}');
  expect(portfolio().thesis_months).toBe(6);
  expect(months).toHaveValue(6);
});
