import { fireEvent, screen, within } from '@testing-library/react';

import { PRIVACY_DEFAULTS, sanitizePrivacy } from '../store/privacySettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { PrivacySettings } from './PrivacySettings.tsx';

const PRIVACY = {
  keys: [
    {
      id: 'alpaca',
      name: 'Alpaca market data',
      set: true,
      env: ['ALPACA_API_KEY_ID', 'ALPACA_API_SECRET_KEY'],
      command: '.\\scripts\\alpaca-keys.ps1',
      used_for: 'Bars, quotes',
    },
    {
      id: 'anthropic',
      name: 'Anthropic (Claude)',
      set: false,
      env: ['ANTHROPIC_API_KEY'],
      command: 'Add ANTHROPIC_API_KEY to .env',
      used_for: 'The Claude tasks',
    },
  ],
  destinations: [
    {
      name: 'Yahoo Finance',
      host: '*.finance.yahoo.com',
      sends: 'A symbol',
      when: 'Bars',
      key: null,
    },
    {
      name: 'Anthropic (Claude)',
      host: 'api.anthropic.com',
      sends: 'The task’s prompt',
      when: 'Only when you ask',
      key: 'anthropic',
    },
  ],
  env_log_level: 'INFO',
};

beforeEach(() => {
  useSettingsStore.setState({ privacy: PRIVACY_DEFAULTS });
  stubApi({ '/api/settings/privacy': { body: PRIVACY } });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Settings › Keys & privacy (DEF11)', () => {
  it('shows each key as set or not with its command, and where what goes', async () => {
    renderWithQuery(<PrivacySettings />);
    const keys = within(await screen.findByRole('list', { name: 'Keys' })).getAllByRole('listitem');
    expect(keys.map((k) => k.textContent)).toEqual([
      expect.stringMatching(/Alpaca market data.*Set.*In \.env as ALPACA_API_KEY_ID/),
      expect.stringMatching(/Anthropic \(Claude\).*Not set.*To set it: Add ANTHROPIC_API_KEY/),
    ]);
    const out = within(screen.getByRole('list', { name: 'What leaves the machine' }));
    expect(out.getAllByRole('listitem').map((d) => d.textContent)).toEqual([
      expect.stringMatching(/\*\.finance\.yahoo\.com.*Key: None/),
      expect.stringMatching(/api\.anthropic\.com.*Key: Anthropic \(Claude\)/),
    ]);
  });

  it('sets the log level at once, and .env’s comes back', async () => {
    renderWithQuery(<PrivacySettings />);
    const level = await screen.findByLabelText('Log level');
    expect(level).toHaveDisplayValue('As .env says (INFO)');
    fireEvent.change(level, { target: { value: 'DEBUG' } });
    expect(useSettingsStore.getState().privacy.log_level).toBe('DEBUG');
    fireEvent.change(level, { target: { value: 'env' } });
    expect(useSettingsStore.getState().privacy.log_level).toBeNull();
  });

  it('lets Claude read the real portfolio only once the switch is on, and keeps the log level', async () => {
    renderWithQuery(<PrivacySettings />);
    const portfolio = await screen.findByRole('checkbox', {
      name: 'Let Claude read my real portfolio',
    });
    expect(portfolio).not.toBeChecked();
    fireEvent.change(screen.getByLabelText('Log level'), { target: { value: 'ERROR' } });
    fireEvent.click(portfolio);
    expect(useSettingsStore.getState().privacy).toEqual({
      log_level: 'ERROR',
      portfolio_tools: true,
      hide_amounts: false,
    });
    expect(sanitizePrivacy({ portfolio_tools: 'yes' }).portfolio_tools).toBe(false);
  });

  it('says so when the backend cannot be read', async () => {
    stubApi({ '/api/settings/privacy': { body: {}, status: 500 } });
    renderWithQuery(<PrivacySettings />);
    expect(await screen.findByText('Could not read the keys’ status.')).toBeVisible();
  });
});
