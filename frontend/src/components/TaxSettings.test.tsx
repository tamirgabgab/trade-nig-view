import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';

import { useSettingsStore } from '../store/settingsStore.ts';
import { LOSS_MODES } from '../store/taxSettings.ts';
import { TaxSettings } from './TaxSettings.tsx';

const losses = () => useSettingsStore.getState().planner.losses;
const radio = (name: string) => screen.getByRole('radio', { name });
const box = (name: string) => screen.getByRole<HTMLInputElement>('checkbox', { name });
const chosen = () =>
  screen.getAllByRole('radio', { checked: true }).map((r) => r.textContent.trim());

describe('Settings › Tax (RM0)', () => {
  beforeEach(() => {
    useSettingsStore.setState(useSettingsStore.getInitialState(), true);
    render(<TaxSettings />);
  });

  it('sets every rule at once by its mode, and shows Custom for another mix', () => {
    expect(chosen()).toEqual(['By the law']);
    fireEvent.click(radio('Lenient'));
    expect(losses()).toEqual(LOSS_MODES.lenient);
    expect(box('Losses from abroad go first against income from abroad').checked).toBe(false);
    fireEvent.click(box('Carry the rest to later years'));
    expect(losses().carry).toBe(false);
    expect(screen.queryAllByRole('radio', { checked: true })).toHaveLength(0);
    expect(screen.getByText(/^Custom:/)).toBeTruthy();
  });

  it('credits the whole foreign tax, or by a stricter tick only what the losses left (ADR 0250)', () => {
    const part = box('Credit foreign tax only on the part of a dividend the losses left');
    expect(part.checked).toBe(false);
    fireEvent.click(part);
    expect(losses()).toEqual({ ...LOSS_MODES.law, pro_rata_credit: true });
    expect(screen.getByText(/^Custom:/)).toBeTruthy();
    fireEvent.click(box('Set losses against dividends too'));
    expect(part.disabled).toBe(true);
  });

  it('taxes a study fund’s real gain, or by a stricter tick the nominal one (ES7)', () => {
    const nominal = box('Tax a study fund’s nominal gain above its ceiling, not the real one');
    expect(nominal.checked).toBe(false);
    fireEvent.click(nominal);
    expect(useSettingsStore.getState().planner.study_nominal).toBe(true);
  });

  it('Strict counts losses against gains only; its first switch turns them off, and back', () => {
    fireEvent.click(radio('Strict'));
    expect(losses()).toEqual(LOSS_MODES.strict);
    fireEvent.click(box('Set losses against gains'));
    expect(losses().set_off).toBe(false);
    expect(chosen()).toEqual(['Strict']);
    expect(box('Carry the rest to later years').disabled).toBe(true);
    fireEvent.click(box('Set losses against gains'));
    expect(losses()).toEqual(LOSS_MODES.strict);
  });

  it('a mode sets a loss bought back too, and a pick of the user holds until the next mode', () => {
    const portfolio = () => useSettingsStore.getState().portfolio;
    const choice = screen.getByLabelText<HTMLSelectElement>(/bought again near the sale/);
    expect(choice.value).toBe('mark');
    fireEvent.click(radio('Strict'));
    expect([choice.value, portfolio().bought_back]).toEqual(['exclude', null]);
    fireEvent.change(choice, { target: { value: 'count' } });
    expect([choice.value, portfolio().bought_back]).toEqual(['count', 'count']);
    expect(chosen()).toEqual(['Strict']);
    fireEvent.click(radio('By the law'));
    expect([choice.value, portfolio().bought_back]).toEqual(['mark', null]);
    for (const [label, typed, key, saved] of [
      ['Near: days before or after the sale', '30', 'bought_back_days', 30],
      ['Smallest saving listed', '500', 'min_saving_ils', 500],
    ] as const) {
      const field = screen.getByLabelText(label);
      fireEvent.change(field, { target: { value: typed } });
      fireEvent.blur(field);
      expect(portfolio()[key]).toBe(saved);
    }
  });

  it('keeps what Now, or wait takes for a later sale, and an emptied field is not 0 (TX3)', () => {
    const portfolio = () => useSettingsStore.getState().portfolio;
    const type = (label: string, typed: string) => {
      fireEvent.change(screen.getByLabelText(label), { target: { value: typed } });
      fireEvent.blur(screen.getByLabelText(label));
    };
    type('Longest wait shown, in days', '90');
    type('Yearly rate for an advance put off', '4.5');
    type('Yearly inflation until a later sale', '2.5');
    expect(portfolio()).toMatchObject({
      max_wait_days: 90,
      wait_rate_pct: 4.5,
      wait_inflation_pct: 2.5,
    });
    type('Yearly rate for an advance put off', '');
    type('Yearly inflation until a later sale', ''); // this one cannot be empty
    expect(portfolio()).toMatchObject({
      wait_rate_pct: null,
      wait_inflation_pct: 2.5,
    });
  });

  it('takes an income for each year, an empty one from the last before it (TX5)', () => {
    const now = new Date().getFullYear();
    const incomes = () => useSettingsStore.getState().portfolio.incomes_ils;
    const field = (year: number) => screen.getByLabelText<HTMLInputElement>(`Income in ${year}`);
    const type = (year: number, typed: string) => {
      fireEvent.change(field(year), { target: { value: typed } });
      fireEvent.blur(field(year));
    };
    expect(screen.queryByLabelText('Income in 2021')).toBeNull(); // before the tax tables
    expect(screen.queryByLabelText(`Income in ${now + 2}`)).toBeNull();
    expect(field(2022).placeholder).toBe('Not counted');
    type(now - 1, '700000');
    type(now + 1, '0');
    expect(incomes()).toEqual({ [now - 1]: 700_000, [now + 1]: 0 });
    expect(field(now).placeholder).toBe(`As in ${now - 1}`);
    expect(field(2022).placeholder).toBe('Not counted');
    type(now + 1, '');
    expect(incomes()).toEqual({ [now - 1]: 700_000 });
    expect(field(now + 1).placeholder).toBe(`As in ${now - 1}`);
  });

  it('keeps what the bank counts a late sale by (TX1)', () => {
    const choice = screen.getByLabelText<HTMLSelectElement>('Your bank counts a sale by');
    expect(choice.value).toBe('unknown');
    fireEvent.change(choice, { target: { value: 'settlement' } });
    expect(useSettingsStore.getState().portfolio.bank_year).toBe('settlement');
  });

  it("sets the half-year report's losses and its reminder (RM3)", () => {
    const portfolio = () => useSettingsStore.getState().portfolio;
    fireEvent.change(screen.getByLabelText('Losses the half-year advance counts'), {
      target: { value: 'lenient' },
    });
    expect(portfolio().advance_losses).toBe('lenient');
    fireEvent.click(radio('Strict')); // the loss rules' mode is not the advance's
    expect(portfolio().advance_losses).toBe('lenient');
    const days = screen.getByLabelText('Remind in Today: days before the report');
    fireEvent.change(days, { target: { value: '0' } });
    fireEvent.blur(days);
    expect(portfolio().advance_remind_days).toBe(0);
  });

  it('the rates and the capital gain keep their place in the document', () => {
    const rate = screen.getByLabelText('Gains tax %');
    fireEvent.change(rate, { target: { value: '30' } });
    fireEvent.blur(rate);
    expect(useSettingsStore.getState().planner.gains_tax_pct).toBe(30);
    fireEvent.change(screen.getByLabelText('Capital gain'), { target: { value: 'nominal' } });
    expect(useSettingsStore.getState().portfolio.tax_base).toBe('nominal');
  });
});
