import { fireEvent, screen, within } from '@testing-library/react';

import { resetSettingsSync } from '../store/settingsSync.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { NUMBER_DEFAULTS } from './formatNumber.ts';
import { SettingsDialog } from './SettingsDialog.tsx';

beforeEach(() => {
  localStorage.clear();
  resetSettingsSync();
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useUiStore.setState({ modal: 'settings', toast: null });
});

function open() {
  renderWithQuery(<SettingsDialog />);
  fireEvent.click(screen.getByRole('tab', { name: 'Numbers' }));
}

/** The preview's cells of one row, by its kind's name. */
function row(name: string): string[] {
  const header = screen.getByRole('rowheader', { name });
  const cells = within(header.closest('tr') as HTMLElement).getAllByRole('cell');
  return cells.map((c) => c.textContent ?? '');
}

describe('Settings › Numbers (DEF1)', () => {
  it('shows today’s look in the preview by default', () => {
    open();
    expect(row('Number')).toEqual(['2.35', '−2.35', '1,234,567.89', '0.00']);
    expect(row('Change, percent')).toEqual(['+2.35%', '−2.35%', '+1,234,567.89%', '0.00%']);
    expect(row('Statistic')).toEqual(['2.345', '−2.345', '1,234,567.891', '0.000']);
    expect(row('Volume')).toEqual(['2.35', '−2.35', '1.23M', '0']);
  });

  it('changes each setting in the store and the preview at once', () => {
    open();
    fireEvent.change(screen.getByRole('combobox', { name: 'Rounding' }), {
      target: { value: 'halfEven' },
    });
    expect(useSettingsStore.getState().numbers.rounding).toBe('halfEven');
    expect(row('Number')[0]).toBe('2.34');
    fireEvent.change(screen.getByRole('combobox', { name: 'Ratio' }), { target: { value: '0' } });
    expect(row('Ratio')).toEqual(['2', '−2', '1,234,568', '0']);
    fireEvent.change(screen.getByRole('combobox', { name: 'Thousands separator' }), {
      target: { value: 'none' },
    });
    fireEvent.change(screen.getByRole('combobox', { name: 'Negative numbers' }), {
      target: { value: 'parens' },
    });
    fireEvent.change(screen.getByRole('combobox', { name: 'Zero' }), {
      target: { value: 'bare' },
    });
    expect(row('Number')).toEqual(['2.34', '(2.34)', '1234567.89', '0']);
    fireEvent.change(screen.getByRole('combobox', { name: 'Large numbers' }), {
      target: { value: '1M' },
    });
    expect(row('Number')[2]).toBe('1.23M');
    fireEvent.click(screen.getByRole('checkbox', { name: 'Plus sign on gains (+1.23%)' }));
    expect(row('Change, percent')[0]).toBe('2.34%');
  });

  it('offers 0 to 2 digits, and up to 4 for statistics and the rate', () => {
    open();
    const options = (name: string) =>
      within(screen.getByRole('combobox', { name })).getAllByRole('option').length;
    expect(options('Percent')).toBe(3);
    expect(options('Money')).toBe(3);
    expect(options('Statistic')).toBe(5);
    expect(options('₪/$ rate')).toBe(5);
  });

  it('fixes the digits of every price, red only drops the minus where coloured', () => {
    open();
    expect(screen.queryByRole('combobox', { name: 'Price digits' })).toBeNull();
    fireEvent.change(screen.getByRole('combobox', { name: 'Prices' }), {
      target: { value: 'fixed' },
    });
    fireEvent.change(screen.getByRole('combobox', { name: 'Price digits' }), {
      target: { value: '4' },
    });
    expect(row('Price (tick 0.01)')[0]).toBe('2.3450');
    fireEvent.change(screen.getByRole('combobox', { name: 'Negative numbers' }), {
      target: { value: 'red' },
    });
    expect(row('Change, percent')[1]).toBe('2.35%'); // coloured: the colour says it
    expect(row('Number')[1]).toBe('−2.35'); // not coloured: the minus stays
    fireEvent.click(screen.getByRole('checkbox', { name: 'Color gains and losses' }));
    expect(useSettingsStore.getState().numbers.colorGains).toBe(false);
    expect(row('Change, percent')[1]).toBe('−2.35%');
  });

  it('Reset section puts the app’s number settings back, with Undo', () => {
    useSettingsStore.getState().set({ numbers: { ...NUMBER_DEFAULTS, rounding: 'trunc' } });
    open();
    fireEvent.click(screen.getByRole('button', { name: 'Reset section' }));
    expect(useSettingsStore.getState().numbers).toEqual(NUMBER_DEFAULTS);
    useUiStore.getState().toast?.action?.run();
    expect(useSettingsStore.getState().numbers.rounding).toBe('trunc');
  });

  it('search finds a number setting', () => {
    renderWithQuery(<SettingsDialog />);
    fireEvent.change(screen.getByRole('searchbox', { name: 'Search settings' }), {
      target: { value: 'round' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Rounding · Numbers' }));
    expect(screen.getByRole('tab', { name: 'Numbers' })).toHaveAttribute('aria-selected', 'true');
  });
});
