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

const constrained = (name: string, w: number[], sharpe: number | null, beats: boolean | null) => ({
  name,
  weights: w,
  in_sample: { mean: 0.09, vol: 0.14, sharpe: 0.64 },
  holdings: 1 / w.reduce((a, v) => a + v * v, 0),
  walked:
    sharpe === null
      ? null
      : {
          mean: 0.07,
          vol: 0.15,
          sharpe,
          periods: 500,
          undefined: 0,
          turnover: 0.8,
          cost: 0.0004,
          beats_equal: beats,
        },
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
        constrained: [
          constrained('equal', [0.5, 0.5], 0.5, null),
          constrained('capped', [0.6, 0.4], 0.52, true),
          constrained('l1', [0.7, 0.3], 0.45, false),
          constrained('mad', [0.55, 0.45], null, null),
        ],
        cost: 0.0005,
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
    expect(last()?.get('cap')).toBe('0.25');
    expect(last()?.get('l1_limit')).toBe('1.6');
    expect(last()?.get('l2')).toBe('1');
    expect(last()?.get('turnover_cost')).toBe('0.5');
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
    // QB2b: the constrained portfolios net of costs, against 1/N in words; MAD walks in the lab.
    const net = screen.getByRole('table', { name: 'Constrained portfolios against 1/N' });
    expect(within(net).getByRole('row', { name: /Long-only, capped/ })).toHaveTextContent(
      'Beats 1/N',
    );
    expect(within(net).getByRole('row', { name: /L1 limit/ })).toHaveTextContent(
      'Does not beat 1/N',
    );
    expect(within(net).getByRole('row', { name: /Least MAD/ })).toHaveTextContent('In the ETF lab');
    const weights = screen.getByRole('table', { name: "The constrained portfolios' weights" });
    expect(within(weights).getByRole('row', { name: /XLK/ })).toHaveTextContent(
      'XLK50.00%40.00%30.00%45.00%',
    );
    expect(screen.getByText(/0\.05% of every trade/)).toBeInTheDocument();
    expect(screen.getAllByRole('status')[0]).toHaveTextContent(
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
