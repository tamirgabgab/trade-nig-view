import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { PRICE_ALERT } from '../test/alertsBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { ScanPanel } from './ScanPanel.tsx';

const NOW = 1_795_700_000;

const row = (over: Record<string, unknown>) => ({
  symbol: 'AAPL',
  display: 'AAPL',
  side: 'long',
  state: 'waiting',
  candidate: false,
  level: 201.5,
  last: 200,
  last_time: NOW - 400,
  age_s: 100,
  distance_pct: 0.75,
  trigger_time: null,
  trigger_price: null,
  volume_low: false,
  relative_volume: 1.8,
  dollar_volume: 5e8,
  note: null,
  ...over,
});

const SCAN = {
  as_of: NOW,
  session_open: NOW - 3600,
  window_end: NOW + 3600,
  rows: [
    row({}),
    row({ symbol: 'MSFT', display: 'MSFT', state: 'triggered', candidate: true,
      trigger_time: NOW - 1200, trigger_price: 410.25, relative_volume: 1.2 }), // prettier-ignore
    row({ symbol: 'TSLA', display: 'TSLA', state: 'no_data', level: null, last: null,
      age_s: null, distance_pct: null, relative_volume: null, note: 'No bar today' }), // prettier-ignore
  ],
  left_out: [{ symbol: '^GSPC', reason: 'not a US stock or ETF' }],
  candidates: 1,
  no_data: 1,
  survivorship: "Today's listed symbols only: stocks delisted since are missing.",
};

const sent: { path: string; body: unknown }[] = [];

beforeEach(() => {
  sent.length = 0;
  useUiStore.setState(useUiStore.getInitialState());
  useChartStore.setState(useChartStore.getInitialState());
  useSettingsStore.setState(useSettingsStore.getInitialState());
  stubApi({
    '/api/scan/orb': (_url, init) => {
      sent.push({ path: 'scan', body: JSON.parse(init?.body as string) });
      return jsonResponse(SCAN);
    },
    '/api/alerts': (_url, init) => {
      sent.push({ path: 'alerts', body: JSON.parse(init?.body as string) });
      return jsonResponse({ ...PRICE_ALERT, title: 'AAPL ORB long trigger', note: null }, 201);
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('ScanPanel', () => {
  it('scans the open watchlist and shows each state, most traded first', async () => {
    renderWithQuery(<ScanPanel />);
    const table = await screen.findByRole('table');
    const rows = within(table).getAllByRole('row').slice(1);
    expect(rows.map((r) => r.textContent)).toEqual([
      expect.stringMatching(/^AAPL ↑Waiting201\.50200\.00 · 2 min old0\.75%1\.80×Alert me$/),
      expect.stringMatching(/^MSFT ↑Matched the rule at 410\.25 \(.+\)/),
      expect.stringMatching(/^TSLA ↑No data/),
    ]);
    const body = sent[0]?.body as { symbols: string[]; scan: Record<string, unknown> };
    expect(body.symbols).toContain('AAPL');
    expect(body.scan).toMatchObject({ side: 'long', minutes: 15, universe: false });
    expect(screen.getByText(/Partial: 1 rows without today’s bars/)).toBeInTheDocument();
    expect(screen.getByText(/Left out: \^GSPC \(not a US stock or ETF\)/)).toBeInTheDocument();
    expect(screen.getByText(/Today's listed symbols only/)).toHaveTextContent(
      'A row matched a rule; it is not a buy and not advice. Paper only.',
    );
  });

  it('Alert me arms the row’s ORB trigger; a click on the symbol shows it', async () => {
    const user = userEvent.setup();
    renderWithQuery(<ScanPanel />);
    await user.click(await screen.findByRole('button', { name: /Alert me on AAPL/ }));
    expect(sent.find((s) => s.path === 'alerts')?.body).toMatchObject({
      symbol: 'AAPL',
      trigger: 'once',
      rule: { kind: 'orb', side: 'long', minutes: 15, volume_x: null, window_end: '15:30' },
    });
    expect(useUiStore.getState().toast?.message).toMatch(/^Alert set: AAPL ORB long trigger/);
    await user.click(screen.getByRole('button', { name: 'MSFT' }));
    expect(useChartStore.getState().symbol).toBe('MSFT');
  });

  it('switches the side and the universe, and scans again on Scan now', async () => {
    const user = userEvent.setup();
    renderWithQuery(<ScanPanel />);
    await screen.findByRole('table');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Side' }), 'both');
    await user.click(screen.getByRole('checkbox', { name: 'Universe' }));
    await user.click(screen.getByRole('button', { name: 'Scan now' }));
    const last = sent.filter((s) => s.path === 'scan').at(-1)?.body;
    expect(last).toMatchObject({ scan: { side: 'both', universe: true } });
  });

  it('follows a Settings change of the side until it is changed here', async () => {
    renderWithQuery(<ScanPanel />);
    await screen.findByRole('table');
    act(() => {
      useSettingsStore.setState((s) => ({ scan: { ...s.scan, side: 'short' } }));
    });
    expect(screen.getByRole('combobox', { name: 'Side' })).toHaveValue('short');
  });
});
