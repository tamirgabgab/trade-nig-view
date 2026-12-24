import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { PRICE_ALERT } from '../test/alertsBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { ALERT_DEFAULTS } from './scanView.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { NOTIFICATION_DEFAULTS } from '../store/notificationSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import { AlertForm } from './AlertForm.tsx';

const sent: unknown[] = [];

beforeEach(() => {
  sent.length = 0;
  useUiStore.setState(useUiStore.getInitialState());
  useChartStore.setState({ ...useChartStore.getInitialState(), symbol: 'AAPL' });
  useSettingsStore.setState(useSettingsStore.getInitialState());
  stubApi({
    '/api/alerts': (_url, init) => {
      sent.push(JSON.parse(init?.body as string));
      const note = 'Its time had passed today: from the next trading day';
      return jsonResponse({ ...PRICE_ALERT, note }, 201);
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('AlertForm’s Telegram switch (NT1)', () => {
  it('starts from its kind’s channel and is sent only once changed', async () => {
    const n = NOTIFICATION_DEFAULTS;
    const off = { ...n.channels.time, telegram: false };
    useSettingsStore.setState({ notifications: { ...n, channels: { ...n.channels, time: off } } });
    const user = userEvent.setup();
    renderWithQuery(<AlertForm attrs={undefined} />);
    const telegram = screen.getByRole('checkbox', { name: 'Send to Telegram' });
    expect(telegram).toBeChecked(); // a price alert's channel
    await user.selectOptions(screen.getByLabelText('Watch'), 'time');
    expect(telegram).not.toBeChecked(); // the time of day's
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(sent[0]).not.toHaveProperty('telegram'); // it follows the kind's later changes
  });

  it('sends its own switch once changed', async () => {
    const user = userEvent.setup();
    renderWithQuery(<AlertForm attrs={undefined} />);
    await user.selectOptions(screen.getByLabelText('Watch'), 'time');
    await user.click(screen.getByRole('checkbox', { name: 'Send to Telegram' }));
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(sent[0]).toMatchObject({ telegram: false, rule: { kind: 'time' } });
  });
});

describe('AlertForm (DT7 kinds)', () => {
  it('a time of day: Before the close follows the time, the date is optional', async () => {
    const user = userEvent.setup();
    renderWithQuery(<AlertForm attrs={undefined} />);
    await user.selectOptions(screen.getByLabelText('Trigger'), 'rearm'); // then another kind
    await user.selectOptions(screen.getByLabelText('Watch'), 'time');
    expect(screen.getByLabelText('Trigger')).toHaveValue('once');
    const box = screen.getByRole('checkbox', { name: /Before the close/ });
    expect(box).toBeChecked(); // 15:55 is after 15:00
    const at = screen.getByLabelText('At (exchange clock)');
    await user.clear(at);
    await user.type(at, '10:00');
    expect(box).not.toBeChecked();
    await user.selectOptions(screen.getByLabelText('Trigger'), 'every');
    expect(screen.queryByRole('option', { name: /Re-arm/ })).toBeNull(); // price alerts only
    await user.type(screen.getByRole('textbox', { name: /Only on/ }), '20/11/2026');
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(sent).toEqual([
      expect.objectContaining({
        title: 'AAPL at 10:00',
        trigger: 'every',
        date: '2026-11-20',
        rule: { kind: 'time', at: '10:00', before_close: false },
      }),
    ]);
    expect(useUiStore.getState().toast?.message).toBe(
      'Created alert: AAPL at 10:00. Its time had passed today: from the next trading day',
    );
  });

  it('a correlation break watches a watchlist, undated (QB5)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<AlertForm attrs={undefined} />);
    await user.selectOptions(screen.getByLabelText('Watch'), 'break');
    expect(await screen.findByRole('option', { name: 'Default' })).toBeInTheDocument();
    expect(screen.queryByRole('textbox', { name: /Only on/ })).toBeNull();
    expect(screen.getByLabelText('Trigger')).toHaveValue('every'); // each stock rings once
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(sent).toEqual([
      {
        symbol: '*',
        title: 'Correlation break in Default',
        trigger: 'every',
        active: true,
        rule: { kind: 'break', watchlist: 'Default' },
      },
    ]);
  });

  it('a % move, the bell and a re-arming price alert start from the settings', async () => {
    useSettingsStore.setState({ alerts: { ...ALERT_DEFAULTS, rearm_pct: 0.5, move_pct: 2,
      bell_after_min: 10 } }); // prettier-ignore
    const user = userEvent.setup();
    // Each Create closes the dialog (its button stays busy): a fresh one each time.
    const fresh = () => renderWithQuery(<AlertForm attrs={undefined} />).unmount;
    let unmount = fresh();
    await user.selectOptions(screen.getByLabelText('Watch'), 'move');
    expect(screen.getByLabelText('Move %')).toHaveValue(2);
    await user.selectOptions(screen.getByLabelText('Direction'), 'down');
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    unmount();
    unmount = fresh();
    await user.selectOptions(screen.getByLabelText('Watch'), 'bell');
    expect(screen.getByLabelText('Minutes after the open')).toHaveValue(10);
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    unmount();
    fresh();
    await user.type(screen.getByLabelText('Level'), '200');
    await user.selectOptions(screen.getByLabelText('Trigger'), 'rearm');
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(sent).toEqual([
      expect.objectContaining({ rule: { kind: 'move', pct: 2, direction: 'down' } }),
      expect.objectContaining({
        title: 'AAPL opening bell +10 min',
        rule: { kind: 'bell', after_min: 10 },
      }),
      expect.objectContaining({
        trigger: 'rearm',
        rearm_pct: 0.5,
        rule: { kind: 'price', direction: 'crossing', level: 200 },
      }),
    ]);
  });
});

describe('AlertForm’s follow-up (NT4)', () => {
  it('a price alert has none unless given its own plan; a time alert offers none', async () => {
    const user = userEvent.setup();
    const { unmount } = renderWithQuery(<AlertForm attrs={undefined} />);
    await user.type(screen.getByLabelText('Level'), '200');
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(sent[0]).not.toHaveProperty('follow_up');
    unmount();
    renderWithQuery(<AlertForm attrs={undefined} />);
    await user.type(screen.getByLabelText('Level'), '200');
    await user.selectOptions(screen.getByLabelText('Follow-up'), 'own');
    await user.selectOptions(screen.getByLabelText('Follow-up side'), 'short');
    await user.selectOptions(screen.getByLabelText('Follow-up stop'), 'atr');
    expect(screen.queryByLabelText('Follow-up exit condition')).toBeNull(); // a rows watcher's
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(sent[1]).toMatchObject({
      rule: { kind: 'price' },
      follow_up: {
        on: true,
        side: 'short',
        horizon: 10,
        stop: { kind: 'atr', value: 2 },
        exit: 'none',
      },
    });
    await user.selectOptions(screen.getByLabelText('Watch'), 'time');
    expect(screen.queryByLabelText('Follow-up')).toBeNull();
  });

  it('leaves out Settings’ exit expression, which only a rows watcher can use', async () => {
    const n = NOTIFICATION_DEFAULTS;
    const plan = { ...n.follow_up.plan, exit: 'expression' as const, exit_expr: 'close < sma(20)' };
    useSettingsStore.setState({ notifications: { ...n, follow_up: { ...n.follow_up, plan } } });
    const user = userEvent.setup();
    renderWithQuery(<AlertForm attrs={undefined} />);
    await user.type(screen.getByLabelText('Level'), '200');
    await user.selectOptions(screen.getByLabelText('Follow-up'), 'own');
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(sent[0]).toMatchObject({ follow_up: { exit: 'none', exit_expr: null } });
  });
});
