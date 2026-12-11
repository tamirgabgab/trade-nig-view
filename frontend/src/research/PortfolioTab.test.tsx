import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useSettingsStore } from '../store/settingsStore.ts';
import { QUANT_DEFAULTS } from '../store/quantSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery as render, stubApi } from '../test/render.tsx';
import { ResearchPage } from './ResearchPage.tsx';

// The Portfolio tab (QB2a, ADR 0143), on a stubbed answer.

const tail = (v: number) => ({
  var: v,
  es: v * 1.3,
  component: [v / 2, v / 2],
  component_es: [0.6 * v, 0.7 * v],
});

const point = (name: string, w: number[] | null, sharpe: number | null, beats: boolean | null) => ({
  name,
  weights: w,
  in_sample: w && { mean: 0.1, vol: 0.15, sharpe: 0.6667 },
  walked: w && { mean: 0.08, vol: 0.16, sharpe, periods: 500, undefined: 0, beats_equal: beats },
  normal: w && tail(0.02),
  historical: w && tail(0.025),
});

function stub(survivorship = false, ill = false) {
  const asked: URL[] = [];
  stubApi({
    '/api/sectors/returns': { body: { groups: [], periods: [], basis: 'total', missing: [] } },
    '/api/sectors/portfolio': (url: URL) => {
      asked.push(url);
      return jsonResponse({
        symbols: [
          { symbol: 'SPY', display: 'SPY', name: 'S&P 500' },
          { symbol: 'XLK', display: 'XLK', name: 'Technology' },
        ],
        grid: 'daily',
        periods: 252,
        as_of: '2026-11-20',
        estimator: 'ledoit_wolf',
        shrinkage: 0.4,
        condition: ill ? 25_000 : 12.3,
        ill_conditioned: ill,
        mean: 'bayes_stein',
        mean_shrinkage: 0.8,
        frontier_mean: [0.05, 0.1, 0.15],
        frontier_vol: [0.12, 0.14, 0.2],
        sharpe_max: 0.9,
        sharpe_unbiased: null,
        level: Number(url.searchParams.get('level')),
        points: [
          point('equal', [0.5, 0.5], 0.5, null),
          point('min_variance', [0.7, 0.3], 0.55, true),
          point('optimum', [0.4, 0.6], 0.4, false),
          point('tangency', null, null, null),
          point('erc', [0.55, 0.45], 0.45, false),
          point('hrp', [0.6, 0.4], 0.48, false),
        ],
        survivorship,
        note: null,
        missing: [],
        failed: [],
      });
    },
  });
  return () => asked.at(-1)?.searchParams;
}

beforeEach(() => {
  useUiStore.setState({ view: 'research' });
  useSettingsStore.setState({
    quant: { ...QUANT_DEFAULTS, cov_window: 500, cov_estimator: 'ewma', mean: 'sample' },
  });
});

describe('the Portfolio tab', () => {
  it('sends Settings › Quant, says which methods beat 1/N and shows a portfolio by holding', async () => {
    const last = stub();
    const user = userEvent.setup();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Portfolio' }));
    const table = await screen.findByRole('table', { name: 'Portfolios against 1/N' });
    expect(last()?.get('window')).toBe('500');
    expect(last()?.get('estimator')).toBe('ewma');
    expect(last()?.get('mean')).toBe('sample');
    expect(last()?.get('ewma_lambda')).toBe('0.94');
    expect(last()?.get('risk_aversion')).toBe('3');
    expect(last()?.get('level')).toBe('0.95');
    expect(last()?.has('group')).toBe(false);
    // The in-sample warning is always there; survivorship only for a group's members.
    expect(screen.getByText('In sample:')).toBeInTheDocument();
    expect(screen.queryByText('Survivorship:')).not.toBeInTheDocument();
    // Against 1/N in words, and the methods that did not win named as such.
    expect(within(table).getByRole('row', { name: /Minimum variance/ })).toHaveTextContent(
      'Beats 1/N',
    );
    expect(within(table).getByRole('row', { name: /Mean-variance/ })).toHaveTextContent(
      'Does not beat 1/N',
    );
    expect(within(table).getByRole('row', { name: /Tangency/ })).toHaveTextContent('Undefined');
    expect(screen.getByRole('status')).toHaveTextContent(
      "Out of sample Minimum variance beat 1/N's Sharpe ratio; 3 of 4 did not.",
    );
    expect(
      screen.getByRole('img', { name: /in-sample efficient frontier of 2 symbols over 252 days/ }),
    ).toBeInTheDocument();
    // Kan and Zhou's estimate below zero: said in words.
    expect(screen.getByText(/nothing is left/)).toBeInTheDocument();

    const holdings = screen.getByRole('table', { name: /^Minimum variance: weights/ });
    expect(within(holdings).getByRole('row', { name: /SPY/ })).toHaveTextContent(
      'SPY70.00%1.00%1.20%1.25%1.50%',
    );
    await user.click(within(table).getByRole('button', { name: 'Equal risk (ERC)' }));
    expect(screen.getByRole('table', { name: /^Equal risk \(ERC\): weights/ })).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText('VaR level'), '0.99');
    expect(last()?.get('level')).toBe('0.99');
  });

  it('warns of survivorship and of an ill-conditioned covariance', async () => {
    stub(true, true);
    const user = userEvent.setup();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Portfolio' }));
    expect(await screen.findByText('Survivorship:')).toBeInTheDocument();
    expect(screen.getByText('Unstable:').parentElement).toHaveTextContent('25,000');
  });
});
