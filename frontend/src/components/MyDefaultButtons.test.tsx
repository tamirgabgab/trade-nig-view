import { act, fireEvent, screen } from '@testing-library/react';

import { useChartStore } from '../store/chartStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubFetchJson } from '../test/render.tsx';
import { RISK_BODY } from '../test/riskBody.ts';
import { RiskPanel } from './RiskPanel.tsx';

beforeEach(() => {
  localStorage.clear();
  useMyDefaults.setState(useMyDefaults.getInitialState());
  useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
  useReplayStore.setState({ mode: 'off', symbol: null, cursor: null });
  stubFetchJson(200, RISK_BODY);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Save as my default (DEF0) on the Risk tab', () => {
  it('opens on the app’s defaults, saves the form, and opens on mine next time', async () => {
    const { unmount } = renderWithQuery(<RiskPanel />);
    expect(screen.getByLabelText('Side')).toHaveValue('long');
    expect(screen.getByRole('button', { name: 'Reset to app default' })).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Side'), { target: { value: 'short' } });
    fireEvent.change(screen.getByLabelText('Confidence'), { target: { value: '0.95' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save as my default' }));
    expect(useMyDefaults.getState().risk).toEqual({ position: 10_000, side: 'short', level: 0.95 });
    expect(useUiStore.getState().toast?.message).toMatch(/Saved as my default/);
    unmount();

    renderWithQuery(<RiskPanel />);
    expect(screen.getByLabelText('Side')).toHaveValue('short');
    expect(screen.getByLabelText('Confidence')).toHaveValue('0.95');
    await screen.findByRole('option', { name: 'Week' }); // the horizons come with the data
    fireEvent.change(screen.getByLabelText('Horizon'), { target: { value: 'week' } });
    fireEvent.click(screen.getByRole('button', { name: 'Reset to app default' }));
    expect(useMyDefaults.getState().risk).toBeNull();
    expect(screen.getByLabelText('Side')).toHaveValue('long');
    expect(screen.getByLabelText('Confidence')).toHaveValue('0.99');
    expect(screen.getByLabelText('Horizon')).toHaveValue('week'); // not part of my default
  });

  it('follows my default when it arrives after the tab opened (from the server, from Settings)', () => {
    renderWithQuery(<RiskPanel />);
    expect(screen.getByLabelText('Side')).toHaveValue('long');
    act(() => {
      useMyDefaults.getState().save('risk', { position: 2500, side: 'short', level: 0.9 });
    });
    expect(screen.getByLabelText('Side')).toHaveValue('short');
    expect(screen.getByLabelText('Confidence')).toHaveValue('0.9');
  });
});
