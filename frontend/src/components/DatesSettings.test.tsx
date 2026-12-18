import { fireEvent, screen, within } from '@testing-library/react';

import { CURRENCY_DEFAULTS } from './formatNumber.ts';
import { resetSettingsSync } from '../store/settingsSync.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { SettingsDialog } from './SettingsDialog.tsx';

beforeEach(() => {
  localStorage.clear();
  resetSettingsSync();
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useUiStore.setState({ modal: 'settings', toast: null });
});

function open(section: string) {
  renderWithQuery(<SettingsDialog />);
  fireEvent.click(screen.getByRole('tab', { name: section }));
}

/** The preview's text of one row, by its name. */
function cell(table: string, name: string): string[] {
  const row = within(screen.getByRole('table', { name: table }))
    .getByRole('rowheader', { name })
    .closest('tr') as HTMLElement;
  return within(row)
    .getAllByRole('cell')
    .map((c) => c.textContent);
}

const choose = (name: string, value: string) => {
  fireEvent.change(screen.getByRole('combobox', { name }), { target: { value } });
};

describe('Settings › Dates & time (DEF2)', () => {
  it('shows today’s look, and each change in the store and the preview at once', () => {
    useSettingsStore.getState().set({ timeZone: 'UTC' });
    open('Dates & time');
    expect(cell('Date preview', 'Day')).toEqual(['20/11/2026']);
    expect(cell('Date preview', 'Clock')).toEqual(['14:30:05 UTC+0']);
    choose('Date format', 'named');
    choose('Clock', '12h');
    choose('Week starts on', 'monday');
    choose('Seconds', 'everywhere');
    fireEvent.click(screen.getByRole('checkbox', { name: /Relative times/ }));
    expect(useSettingsStore.getState().dates).toEqual({
      format: 'named',
      clock: '12h',
      weekStart: 'monday',
      seconds: 'everywhere',
      relative: true,
      icsEventMin: 30,
      icsMonths: 12,
    });
    expect(cell('Date preview', 'Day')).toEqual(['20 Nov 2026']);
    expect(cell('Date preview', 'Month')).toEqual(['Nov 2026']);
    expect(cell('Date preview', 'Bar')).toEqual(['20 Nov 2026 2:30 PM']);
    expect(cell('Date preview', 'Event')).toEqual(['3 min ago']);
    choose('Time zone', 'Asia/Jerusalem');
    expect(useSettingsStore.getState().timeZone).toBe('Asia/Jerusalem');
    expect(cell('Date preview', 'Clock')).toEqual(['4:30:05 PM UTC+2']);
    const ics = screen.getByLabelText('Calendar export: a timed event lasts (minutes)');
    fireEvent.change(ics, { target: { value: '45' } });
    fireEvent.blur(ics);
    expect(useSettingsStore.getState().dates.icsEventMin).toBe(45);
  });

  it('Reset section puts the dates and the time zone back', () => {
    useSettingsStore.getState().set({ timeZone: 'UTC' });
    open('Dates & time');
    choose('Date format', 'iso');
    fireEvent.click(screen.getByRole('button', { name: 'Reset section' }));
    expect(useSettingsStore.getState().dates.format).toBe('dmy');
    expect(useSettingsStore.getState().timeZone).toBe(useSettingsStore.getInitialState().timeZone);
  });
});

describe('Settings › Currency (DEF2)', () => {
  it('writes the shekel and the dollar as chosen, before or after the number', () => {
    open('Currency');
    expect(cell('Currency preview', 'Shekels')).toEqual(['₪1,234.00', '−₪1,234.00']);
    choose('Shekel sign', 'ILS');
    choose('Dollar sign', 'USD');
    expect(cell('Currency preview', 'Shekels')).toEqual(['ILS 1,234.00', '−ILS 1,234.00']);
    expect(cell('Currency preview', 'Dollars')[0]).toBe('USD 1,234.00');
    choose('Sign’s place', 'after');
    expect(cell('Currency preview', 'Shekels')).toEqual(['1,234.00 ILS', '−1,234.00 ILS']);
    expect(useSettingsStore.getState().currency).toEqual({
      ...CURRENCY_DEFAULTS,
      shekel: 'ILS',
      dollar: 'USD',
      place: 'after',
    });
  });

  it('writes the euro, the pound and London’s pence, and a card’s total at home (DEF5)', () => {
    open('Currency');
    choose('Euro sign', 'EUR');
    choose('Pound sign', 'GBP');
    expect(cell('Currency preview', 'Euros')[0]).toBe('EUR 1,234.00');
    expect(cell('Currency preview', 'Pounds')[0]).toBe('GBP 1,234.00');
    expect(cell('Currency preview', 'Pence (London)')[0]).toBe('1,234.00p');
    // ₪12,345 at 3.70 ₪ per $.
    expect(cell('Currency preview', 'A card’s total')).toEqual(['₪12,345.00']);
    choose('Home currency', 'USD');
    expect(cell('Currency preview', 'A card’s total')).toEqual(['$3,336.49']);
    fireEvent.click(screen.getByRole('checkbox', { name: /Totals in both currencies/ }));
    expect(cell('Currency preview', 'A card’s total')).toEqual(['$3,336.49 (₪12,345.00)']);
    expect(useSettingsStore.getState().currency).toMatchObject({
      euro: 'EUR',
      pound: 'GBP',
      home: 'USD',
      brackets: true,
    });
  });
});
