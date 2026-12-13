import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useUiStore, type WatcherSeed } from '../store/uiStore.ts';
import { PRICE_ALERT } from '../test/alertsBody.ts';
import { INDICATORS, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import templates from './watcherTemplatesSaved.json';
import { WatcherDialog } from './WatcherDialog.tsx';

const FIELDS = {
  fields: [
    { id: 'price', label: 'Price', kind: 'price', description: '' },
    { id: 'change_pct', label: 'Change %', kind: 'pct', description: '' },
  ],
  sectors: [],
  regimes: [],
};

let posted: unknown[] = [];

beforeEach(() => {
  posted = [];
  useUiStore.setState({ ...useUiStore.getInitialState(), modal: 'watcher' });
  useChartStore.setState({ ...useChartStore.getInitialState(), symbol: 'AAPL' });
  stubApi({
    '/api/symbols': { body: [] },
    '/api/indicators': { body: INDICATORS },
    '/api/screens/fields': { body: FIELDS },
    '/api/alerts': (_url, init) => {
      posted.push(JSON.parse(init?.body as string));
      return jsonResponse({ ...PRICE_ALERT, note: null }, 201);
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Create watcher (NT2)', () => {
  it('creates a template’s watcher on a watchlist, re-arming after the settings’ bars', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher template' }),
      'golden_cross',
    );
    await user.selectOptions(
      await screen.findByRole('combobox', { name: 'Watcher symbols' }),
      'Default',
    );
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(useUiStore.getState().modal).toBeNull();
    });
    expect(posted).toEqual([
      {
        symbol: 'AAPL',
        title: 'Golden cross',
        trigger: 'rearm',
        active: true,
        rule: {
          kind: 'watcher',
          filters: templates.golden_cross,
          interval: '1D',
          adjusted: true,
          extended: false,
          scope: { watchlist: 'Default' },
          rearm_bars: 3,
          cooldown: 0,
        },
      },
    ]);
    expect(useUiStore.getState().toast?.message).toBe('Created watcher: Golden cross');
  });

  it('starts from the screen it was opened on (Watch this screen)', async () => {
    useUiStore.setState({
      modal: 'watcher',
      watcherSeed: {
        title: 'Movers',
        filters: templates.squeeze_release as WatcherSeed['filters'],
        scope: { universe: 'trading' },
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    expect(screen.getByRole('textbox', { name: 'Watcher name' })).toHaveValue('Movers');
    expect(screen.getByRole('combobox', { name: 'Watcher symbols' })).toHaveValue('\u0000trading');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Watcher trigger' }), 'every');
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      title: 'Movers',
      trigger: 'every',
      rule: { filters: templates.squeeze_release, scope: { universe: 'trading' } },
    });
  });

  it('offers extended hours on 1m to 30m bars only', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    const bars = screen.getByRole('combobox', { name: 'Watcher interval' });
    expect(screen.queryByRole('checkbox', { name: 'Extended hours' })).toBeNull();
    await user.selectOptions(bars, '5m');
    expect(screen.getByRole('checkbox', { name: 'Extended hours' })).toBeInTheDocument();
    await user.selectOptions(bars, '1h');
    expect(screen.queryByRole('checkbox', { name: 'Extended hours' })).toBeNull();
  });

  it('watches the research universe on daily bars only, once a night', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    const bars = screen.getByRole('combobox', { name: 'Watcher interval' });
    await user.selectOptions(bars, '1h');
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher symbols' }),
      '\u0000research',
    );
    expect(bars).toHaveValue('1D');
    expect(bars).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({ rule: { interval: '1D', scope: { universe: 'research' } } });
  });
});
