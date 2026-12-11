import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useSettingsStore } from '../store/settingsStore.ts';
import { QUANT_DEFAULTS } from '../store/quantSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery as render, stubApi } from '../test/render.tsx';
import { ResearchPage } from './ResearchPage.tsx';

// The Residuals tab (QB1, ADR 0142), on a stubbed answer.

const row = (symbol: string, s: number | null) => ({
  symbol,
  display: symbol,
  name: `${symbol} Inc.`,
  sector: 'Information Technology',
  benchmark: 'XLK',
  last: '2026-11-20',
  beta_market: 1.1,
  beta_sector: 0.42,
  r2: 0.6123,
  resid_vol: 0.18,
  s,
  half_life: s === null ? null : 6.5,
  kappa: s === null ? null : 26.87,
});

function stub() {
  const asked: URL[] = [];
  stubApi({
    '/api/sectors/returns': { body: { groups: [], periods: [], basis: 'total', missing: [] } },
    '/api/sectors/residuals': (url: URL) => {
      asked.push(url);
      const symbol = url.searchParams.get('symbol');
      return jsonResponse({
        market: 'SPY',
        window: Number(url.searchParams.get('window')),
        min_half_life: Number(url.searchParams.get('min_half_life')),
        max_half_life: Number(url.searchParams.get('max_half_life')),
        rows: [row('NVDA', -1.6), row('MSFT', 0.3), row('AAPL', null)],
        series:
          symbol === null
            ? null
            : {
                symbol,
                benchmark: 'XLK',
                time: ['2026-11-18', '2026-11-19', '2026-11-20'],
                s: [null, -0.8, -1.6],
                cumulative: [0, -0.01, -0.03],
              },
        survivorship: true,
        missing: [],
        failed: [],
      });
    },
  });
  return () => asked.at(-1)?.searchParams;
}

beforeEach(() => {
  useUiStore.setState({ view: 'research' });
  useSettingsStore.setState({ quant: { ...QUANT_DEFAULTS, window: 90 } });
});

describe('the Residuals tab', () => {
  it('lists each stock with its betas and s-score, marks the candidates and opens a series', async () => {
    const last = stub();
    const user = userEvent.setup();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Residuals' }));
    expect(await screen.findByRole('note')).toHaveTextContent('Survivorship:');
    // Settings › Quant's window and band go with the request.
    expect(last()?.get('window')).toBe('90');
    expect(last()?.get('min_half_life')).toBe('2');
    expect(last()?.get('max_half_life')).toBe('30');
    // Residuals read adjusted closes: no total or price switch here.
    expect(screen.queryByRole('radio', { name: 'Total return' })).not.toBeInTheDocument();

    const table = await screen.findByRole('table', { name: 'Residuals by stock' });
    const nvda = within(table).getByRole('row', { name: /NVDA/ });
    expect(nvda).toHaveTextContent('XLK1.100.420.61218.00%6.50d26.87−1.60');
    expect(nvda.className).not.toBe('');
    expect(within(table).getByRole('row', { name: /MSFT/ }).className).toBe('');
    // No s-score outside the half-life band.
    expect(within(table).getByRole('row', { name: /AAPL/ })).toHaveTextContent('——');

    await user.click(within(table).getByRole('button', { name: 'NVDA' }));
    expect(
      await screen.findByRole('img', {
        name: /^NVDA's s-score against SPY and XLK.*−1.60 at the end$/,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('img', { name: /^NVDA's cumulative residual return .*−3.00%$/ }),
    ).toBeInTheDocument();
    expect(last()?.get('symbol')).toBe('NVDA');
  });
});
