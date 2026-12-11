import { fireEvent, render, screen } from '@testing-library/react';

import { QUANT_DEFAULTS } from '../store/quantSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { QuantSettings } from './QuantSettings.tsx';

describe('Settings › Quant (QB1, QB2a)', () => {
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
});
