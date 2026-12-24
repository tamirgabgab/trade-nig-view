import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, it } from 'vitest';

import { useSettingsStore } from '../store/settingsStore.ts';
import { GainColorFields } from './GainColorFields.tsx';
import { applyGainColors } from './gainColors.ts';

const root = document.documentElement;
/** The theme's tokens the module reads (jsdom has no stylesheet). */
const DARK = {
  '--color-bg': '#0f0f0f',
  '--color-surface': '#1f1f1f',
  '--color-surface-raised': '#2a2a2a',
  '--color-hover': '#2a2a2a',
  '--color-accent-soft': 'rgb(41 98 255 / 18%)',
  '--color-text': '#dbdbdb',
  '--color-text-strong': '#ffffff',
};
const token = (name: string) => root.style.getPropertyValue(name);

beforeEach(() => {
  for (const [k, v] of Object.entries(DARK)) root.style.setProperty(k, v);
  useSettingsStore.setState({ pnl: 'my_colors', gainColor: null, lossColor: null });
});
afterEach(() => {
  root.removeAttribute('style');
});

it('writes the picked side only, and clears it when it is reset', () => {
  applyGainColors(root, { gain: '#000080', loss: null });
  expect(token('--color-up-text')).toMatch(/^#[0-9a-f]{6}$/);
  expect(token('--color-up-text')).not.toBe('#000080'); // navy cannot be read on the dark theme
  expect(token('--color-gain-fill')).toBe('#000080');
  expect(token('--color-down-text')).toBe('');
  expect(token('--color-up')).toBe(''); // the chart's candles are never moved
  applyGainColors(root, { gain: null, loss: null });
  expect(token('--color-up-text')).toBe('');
  expect(token('--color-gain-fill')).toBe('');
});

it('saves a picked colour, and Reset colors gives the theme its own back', () => {
  render(<GainColorFields />);
  expect(screen.getByRole('button', { name: 'Reset colors' })).toBeDisabled();
  fireEvent.change(screen.getByLabelText('Gains'), { target: { value: '#3366ff' } });
  fireEvent.change(screen.getByLabelText('Losses'), { target: { value: '#ff9900' } });
  expect(useSettingsStore.getState()).toMatchObject({ gainColor: '#3366ff', lossColor: '#ff9900' });
  fireEvent.click(screen.getByRole('button', { name: 'Reset colors' }));
  expect(useSettingsStore.getState()).toMatchObject({ gainColor: null, lossColor: null });
});

it('says when the two are hard to tell apart', async () => {
  applyGainColors(root, { gain: '#3366ff', loss: '#3a6cff' });
  render(<GainColorFields />);
  expect(await screen.findByText(/hard to tell apart/)).toBeInTheDocument();
});

it('says when one is close to the correlation colours', async () => {
  root.style.setProperty('--color-corr-pos', '#2f6fe4');
  applyGainColors(root, { gain: '#3366ff', loss: '#ff9900' });
  render(<GainColorFields />);
  expect(await screen.findByText(/Close to the correlation colors/)).toBeInTheDocument();
  expect(screen.queryByText(/hard to tell apart/)).toBeNull();
});
