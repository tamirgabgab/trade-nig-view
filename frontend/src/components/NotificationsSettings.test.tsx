import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { AGENTS_DEFAULTS } from '../store/agentSettings.ts';
import { NOTIFICATION_DEFAULTS } from '../store/notificationSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { NotificationsSettings } from './NotificationsSettings.tsx';

const STATUS = {
  configured: true,
  enabled: true,
  offline: false,
  state: 'ok',
  last_sent: null,
  last_error: null,
  pending: 2,
  stale: 0,
  unconfirmed: 1,
  failed: 0,
  sent_today: 7,
  retry_at: null,
};

beforeEach(() => {
  useSettingsStore.setState({ notifications: NOTIFICATION_DEFAULTS, agents: AGENTS_DEFAULTS });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Settings › Notifications (NT1)', () => {
  it('shows Telegram’s state and sends a test message', async () => {
    const sent = vi.fn(() => Promise.resolve(new Response(null, { status: 204 })));
    stubApi({ '/api/notify': { body: STATUS }, '/api/notify/test': sent });
    renderWithQuery(<NotificationsSettings />);
    expect(await screen.findByText('Set up and sending.')).toBeVisible();
    expect(screen.getByText(/Today 7 sent; waiting 2, stale 0, unconfirmed 1/)).toBeVisible();
    await userEvent.click(screen.getByRole('button', { name: 'Send a test message' }));
    expect(await screen.findByText('Sent: look at your phone.')).toBeVisible();
    expect(sent).toHaveBeenCalledOnce();
  });

  it('points to the setup script and turns the test off when the bot is not set up', async () => {
    stubApi({ '/api/notify': { body: { ...STATUS, configured: false, state: 'not_set_up' } } });
    renderWithQuery(<NotificationsSettings />);
    expect(await screen.findByText('Not set up.')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Send a test message' })).toBeDisabled();
    expect(screen.getByText('.\\scripts\\telegram-setup.ps1')).toBeVisible();
  });

  it('saves the switches, the numbers, the times and each kind’s channels at once', async () => {
    stubApi({ '/api/notify': { body: STATUS } });
    renderWithQuery(<NotificationsSettings />);
    const n = () => useSettingsStore.getState().notifications;
    fireEvent.click(screen.getByRole('checkbox', { name: 'Send alerts to Telegram' }));
    expect(n().telegram).toBe(false);
    fireEvent.click(screen.getByRole('checkbox', { name: 'Drop what rings in quiet hours' }));
    expect(n().quiet_drop).toBe(true);
    fireEvent.click(screen.getByRole('checkbox', { name: 'Time of day: Telegram' }));
    expect(n().channels.time.telegram).toBe(false);
    expect(n().channels.price.telegram).toBe(true);
    const from = screen.getByRole('textbox', { name: 'Quiet from' });
    await userEvent.clear(from);
    await userEvent.type(from, '2230{Enter}');
    await waitFor(() => {
      expect(n().quiet_from).toBe('22:30');
    });
    const cap = screen.getByRole('spinbutton', { name: 'Messages a day' });
    await userEvent.clear(cap);
    await userEvent.type(cap, '20{Enter}');
    expect(n().daily_cap).toBe(20);
  });
});
