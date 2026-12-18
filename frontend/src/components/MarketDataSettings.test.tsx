import { fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { MARKET_DATA_DEFAULTS } from '../store/dataSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { renderWithQuery, SETTINGS_STATUS, stubApi } from '../test/render.tsx';
import { MarketDataSettings } from './MarketDataSettings.tsx';

beforeEach(() => {
  useSettingsStore.setState({ marketData: MARKET_DATA_DEFAULTS });
  stubApi({});
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const providers = () =>
  within(screen.getByRole('list', { name: 'Providers' }))
    .getAllByRole('listitem')
    .map((li) => li.textContent);

describe('Settings › Market data (DEF5)', () => {
  it('shows each provider’s key as set or not, and keeps one without a key off', async () => {
    renderWithQuery(<MarketDataSettings />);
    await screen.findByRole('list', { name: 'Providers' });
    expect(providers()).toEqual([
      expect.stringContaining('No key needed'),
      expect.stringContaining('Key set'),
      expect.stringContaining('No key: Add TIINGO_API_KEY to .env'),
    ]);
    // Yahoo alone runs: it cannot be turned off; Tiingo has no key: it cannot be turned on.
    expect(screen.getByRole('checkbox', { name: 'Yahoo' })).toBeDisabled();
    expect(screen.getByRole('checkbox', { name: 'Tiingo' })).toBeDisabled();
    expect(screen.queryByText(/apply after a restart/)).toBeNull();
  });

  it('puts Alpaca first; the order waits for a restart, and .env’s order comes back', async () => {
    const user = userEvent.setup();
    renderWithQuery(<MarketDataSettings />);
    await user.click(await screen.findByRole('checkbox', { name: 'Alpaca' }));
    await user.click(screen.getByRole('button', { name: 'Move Alpaca up' }));
    expect(useSettingsStore.getState().marketData.providers).toEqual(['alpaca', 'yahoo']);
    expect(screen.getByText(/apply after a restart/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: /Use .env’s order \(Yahoo\)/ }));
    expect(useSettingsStore.getState().marketData.providers).toBeNull();
    expect(screen.queryByText(/apply after a restart/)).toBeNull();
  });

  it('applies the freshness at once and shows .env’s values beside the empty ones', async () => {
    renderWithQuery(<MarketDataSettings />);
    const quotes = await screen.findByLabelText('Watchlist prices every');
    fireEvent.change(quotes, { target: { value: '5' } });
    expect(useSettingsStore.getState().marketData.quotes_s).toBe(5);
    // REFRESH_TTL_S=300: five minutes until the field is set.
    expect(screen.getByLabelText('Other bars cached (minutes)')).toHaveValue(5);
    const news = screen.getByLabelText('Headlines every (minutes)');
    fireEvent.change(news, { target: { value: '15' } });
    fireEvent.blur(news);
    expect(useSettingsStore.getState().marketData.news_min).toBe(15);
    const background = screen.getByLabelText('Background checks every (minutes)');
    expect(background).toHaveValue(15);
    fireEvent.change(background, { target: { value: '3' } });
    fireEvent.blur(background);
    expect(useSettingsStore.getState().marketData.background_min).toBe(15); // under 5: refused
    fireEvent.change(background, { target: { value: '30' } });
    fireEvent.blur(background);
    expect(useSettingsStore.getState().marketData.background_min).toBe(30);
  });

  it('shows the dollar now with its day and source, and takes the source', async () => {
    renderWithQuery(<MarketDataSettings />);
    expect(await screen.findByText('USD/ILS 3.712 on 04/12/2026 (Bank of Israel)')).toBeVisible();
    fireEvent.change(screen.getByLabelText('Dollar rate source'), { target: { value: 'yahoo' } });
    expect(useSettingsStore.getState().marketData.fx_source).toBe('yahoo');
  });

  it('says Offline is forced when OFFLINE=1 is in the environment', async () => {
    stubApi({
      '/api/settings/status': { body: { ...SETTINGS_STATUS, offline: true, offline_forced: true } },
    });
    renderWithQuery(<MarketDataSettings />);
    const offline = await screen.findByRole('checkbox', { name: /Offline/ });
    expect(offline).toBeChecked();
    expect(offline).toBeDisabled();
    expect(screen.getByText(/is set in the environment/)).toBeVisible();
  });

  it('reads the rate again from the source chosen, before it is saved', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/settings/status': (url) => {
        const yahoo = url.searchParams.get('fx_source') === 'yahoo';
        const usd_ils = yahoo
          ? { day: '2026-12-05', rate: 3.7, source: 'yahoo' }
          : SETTINGS_STATUS.usd_ils;
        return Promise.resolve(Response.json({ ...SETTINGS_STATUS, usd_ils }));
      },
    });
    renderWithQuery(<MarketDataSettings />);
    await screen.findByText(/\(Bank of Israel\)/);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Dollar rate source' }), 'yahoo');
    expect(await screen.findByText(/USD\/ILS 3\.700 .*\(Yahoo\)/)).toBeInTheDocument();
  });
});
