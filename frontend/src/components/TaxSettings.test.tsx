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

  it('the rates and the capital gain keep their place in the document', () => {
    const rate = screen.getByLabelText('Gains tax %');
    fireEvent.change(rate, { target: { value: '30' } });
    fireEvent.blur(rate);
    expect(useSettingsStore.getState().planner.gains_tax_pct).toBe(30);
    fireEvent.change(screen.getByLabelText('Capital gain'), { target: { value: 'nominal' } });
    expect(useSettingsStore.getState().portfolio.tax_base).toBe('nominal');
  });
});
