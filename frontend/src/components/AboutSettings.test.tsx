import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { chartLibraryVersion } from '../chart/libraryVersion.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { AboutSettings } from './AboutSettings.tsx';

const DIAGNOSTICS = {
  app: '0.1.0',
  python: '3.13.1',
  os: 'Windows-11',
  data_dir: 'C:\\Users\\me\\chartlab\\data',
  keys: { alpaca: true, anthropic: false, tiingo: false },
  offline: false,
  providers: ['yahoo'],
  log_level: 'INFO',
  revision: 4,
  schema_version: 3,
  changed: { 'chart.grid': 'off' },
};

beforeEach(() => {
  stubApi({ '/api/diagnostics': { body: DIAGNOSTICS } });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('AboutSettings', () => {
  it('shows the attribution notice, the link to TradingView and the licence (ADR 0101)', () => {
    renderWithQuery(<AboutSettings />);
    expect(
      screen.getByText('TradingView Lightweight Charts™ — Copyright (c) 2025 TradingView, Inc.'),
    ).toBeVisible();
    expect(screen.getByRole('link', { name: 'tradingview.com' })).toHaveAttribute(
      'href',
      'https://www.tradingview.com/',
    );
    expect(screen.getByRole('link', { name: 'Apache License, Version 2.0' })).toHaveAttribute(
      'href',
      'https://www.apache.org/licenses/LICENSE-2.0',
    );
  });

  it('shows the versions and the data folder, and copies the diagnostics (DEF11)', async () => {
    const user = userEvent.setup();
    const writeText = vi.spyOn(navigator.clipboard, 'writeText');
    renderWithQuery(<AboutSettings />);
    expect(await screen.findByText('3.13.1')).toBeVisible();
    expect(screen.getByText('C:\\Users\\me\\chartlab\\data')).toBeVisible();
    expect(screen.getByText(chartLibraryVersion)).toBeVisible();
    expect(chartLibraryVersion).toMatch(/^5\.\d+\.\d+/);
    await user.click(screen.getByRole('button', { name: 'Copy diagnostics' }));
    await waitFor(() => {
      expect(writeText).toHaveBeenCalledOnce();
    });
    const copied: unknown = JSON.parse(String(writeText.mock.calls[0]?.[0]));
    expect(copied).toEqual({ ...DIAGNOSTICS, lightweight_charts: chartLibraryVersion });
    expect(useUiStore.getState().toast?.message).toBe('Copied the diagnostics (no key is in them)');
  });
});
