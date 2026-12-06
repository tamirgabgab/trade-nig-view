import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import type { Forecast } from '../api/forecast.ts';
import { parseRegime } from '../api/regime.ts';
import { parseRisk } from '../api/risk.ts';
import { parseVolatility } from '../api/volatility.ts';

import { useChartStore } from '../store/chartStore.ts';
import { sanitizeFolds, useFoldStore } from '../store/foldStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { REGIME_BODY } from '../test/regimeBody.ts';
import { renderWithQuery, stubFetchJson } from '../test/render.tsx';
import { RISK_BODY } from '../test/riskBody.ts';
import { BODY as VOL_BODY } from '../test/volatilityBody.ts';
import { ForecastHorizons } from './ForecastHorizons.tsx';
import { RegimeDetails } from './RegimeDetails.tsx';
import { RiskDetails } from './RiskDetails.tsx';
import { DEFAULT_RISK_VIEW } from './riskView.ts';
import { forecastVerdict, regimeVerdict, riskVerdict, volatilityVerdict } from './verdicts.ts';
import { VolatilityDetails } from './VolatilityDetails.tsx';
import { RegimePanel } from './RegimePanel.tsx';
import { RiskPanel } from './RiskPanel.tsx';

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });

beforeEach(() => {
  useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
  useReplayStore.setState({ mode: 'off', symbol: null, cursor: null });
  useFoldStore.setState({
    open: {
      regime: false,
      forecast: false,
      risk: false,
      volatility: false,
      trade_plan: false,
      setup_history: false,
      news: false,
    },
  });
});

describe('the verdict panels (G2)', () => {
  it('open on the card, keep the details folded until asked, and remember the fold', async () => {
    stubFetchJson(200, RISK_BODY);
    renderWithQuery(<RiskPanel />);
    const card = await screen.findByRole('region', { name: 'Headline' });
    expect(card).toHaveTextContent('5.00%');
    expect(card).toHaveTextContent('Backtest: rejected at 5%');
    const table = screen.getByRole('table', { name: 'VaR and ES by method', hidden: true });
    expect(table).not.toBeVisible();
    fireEvent.click(screen.getByText('Details'));
    await waitFor(() => {
      expect(useFoldStore.getState().open.risk).toBe(true);
    });
    expect(table).toBeVisible();
    // The card and the table read the same selects (one set, above the card).
    expect(screen.getAllByLabelText('Horizon')).toHaveLength(1);
    fireEvent.change(screen.getByLabelText('Horizon'), { target: { value: 'week' } });
    expect(within(table).getByRole('row', { name: /Normal/ })).toHaveTextContent('10.00%');
    // The week has no FHS estimate: no card, the heading instead.
    expect(screen.queryByRole('region', { name: 'Headline' })).toBeNull();
  });

  it('records the fold on the click, even if the panel unmounts it before the toggle event', async () => {
    stubFetchJson(200, RISK_BODY);
    const { unmount } = renderWithQuery(<RiskPanel />);
    await screen.findByRole('region', { name: 'Headline' });
    fireEvent.click(screen.getByText('Details'));
    unmount(); // as a skeleton would, straight after the click
    expect(useFoldStore.getState().open.risk).toBe(true);
  });

  it("shows the replay cursor's verdict, never a later one, while a step back loads", async () => {
    let release: (() => void) | null = null;
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (!url.includes('origin=')) return Promise.resolve(json(REGIME_BODY));
        // The earlier bar's answer waits until the test releases it.
        return new Promise<Response>((resolve) => {
          release = () => {
            resolve(json({ ...REGIME_BODY, label: 'random', last_time: '2026-06-01' }));
          };
        });
      }),
    );
    renderWithQuery(<RegimePanel />);
    expect(await screen.findByText('Trending · wild')).toBeVisible();
    act(() => {
      useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: '2026-06-01' });
    });
    await waitFor(() => {
      expect(screen.queryByText('Trending · wild')).toBeNull();
    });
    expect(screen.queryByRole('region', { name: 'Headline' })).toBeNull();
    await waitFor(() => {
      expect(release).not.toBeNull();
    });
    act(() => {
      release?.();
    });
    expect(await screen.findByText('Random · wild')).toBeVisible();
  });
});

describe("the card's key number is the details' own", () => {
  it('regime: the bootstrap p', () => {
    const regime = parseRegime(REGIME_BODY);
    render(<RegimeDetails regime={regime} />);
    const p = regimeVerdict(regime).key.replace('p = ', '');
    expect(screen.getByText(new RegExp(`bootstrap p = ${p}`))).toBeVisible();
  });

  it('risk: the FHS VaR', () => {
    const risk = parseRisk(RISK_BODY);
    render(<RiskDetails risk={risk} position={null} />);
    const key = riskVerdict(risk, DEFAULT_RISK_VIEW, null)?.key ?? 'none';
    const table = screen.getByRole('table', { name: 'VaR and ES by method' });
    expect(within(table).getByRole('row', { name: /Historical/ })).toHaveTextContent(key);
  });

  it("volatility: the main horizon's Now", () => {
    const v = parseVolatility(VOL_BODY);
    render(<VolatilityDetails v={v} annual />);
    const key = volatilityVerdict(v, true)?.verdict.key.replace('%', '') ?? 'none';
    const table = screen.getByRole('table', { name: 'Volatility per horizon' });
    const now = within(within(table).getByRole('row', { name: /Month/ })).getAllByRole('cell')[0];
    expect(now).toHaveTextContent(key);
  });

  it('forecast: the median of the last bar ahead', () => {
    const forecast: Forecast = {
      symbol: 'AAPL',
      model: 'c',
      auto: true,
      params: { window: 500, ridge: 100, lags: 3 },
      lastTime: '2026-11-20',
      lastClose: 100,
      levels: [0.025, 0.1, 0.25, 0.5, 0.75, 0.9, 0.975],
      horizons: [1, 2].map((h) => ({
        h,
        open: [90, 94, 97, 100, 103, 106, 110],
        high: [90, 94, 97, 101, 103, 106, 110],
        low: [90, 94, 97, 99, 103, 106, 110],
        close: [90, 94, 97, 100 + h / 3, 103, 106, 110],
        closePercentiles: [],
        pUp: 0.5,
        expectedRange: 0.02,
      })),
      validation: [],
      coefficients: [],
      tuning: [],
    };
    render(<ForecastHorizons forecast={forecast} decimals={2} />);
    const key = forecastVerdict(forecast, 2)?.key ?? 'none';
    const rows = within(screen.getByRole('table', { name: 'Forecast per bar ahead' })).getAllByRole(
      'row',
    );
    expect(rows.at(-1)).toHaveTextContent(key);
  });
});

describe('sanitizeFolds', () => {
  it('keeps only booleans that are true, closed otherwise', () => {
    expect(sanitizeFolds({ open: { regime: true, risk: 'yes', other: true } })).toEqual({
      regime: true,
      forecast: false,
      risk: false,
      volatility: false,
      trade_plan: false,
      setup_history: false,
      news: false,
    });
    expect(sanitizeFolds(null)).toEqual(sanitizeFolds({}));
  });
});
