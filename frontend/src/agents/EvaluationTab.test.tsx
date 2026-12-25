import { fireEvent, screen } from '@testing-library/react';

import type { Calibration, Evaluation } from '../api/evaluation.ts';
import { renderWithQuery } from '../test/render.tsx';
import { EvaluationTab } from './EvaluationTab.tsx';

const NONE: Calibration = {
  enough: { have: 12, need: 100, ok: false },
  n: 60,
  forecast: [],
  observed: [],
  count: [],
  brier: null,
  brier_base: null,
};

const EVALUATION: Evaluation = {
  currency: 'ILS',
  sessions: 62,
  band: {
    status: 'ready',
    exact: true,
    returns: 740,
    p5: [1, 2, 3],
    p50: [2, 3, 4],
    p95: [3, 4, 5],
    lower: [0, 1, 2],
    state: 'below',
  },
  forward: { enough: { have: 10, need: 60, ok: false }, annual: null, psr: null },
  excess: { enough: { have: 10, need: 60, ok: false }, annual: null, psr: null },
  track: { out_of_sample: 1.2, needed: 420, months_left: 19.5, own: null },
  rolling: [],
  trades: {
    enough: { have: 3, need: 20, ok: false },
    hit_rate: null,
    average_win: null,
    average_loss: null,
  },
  calibration: NONE,
  history: {
    enough: { have: 300, need: 100, ok: true },
    n: 1500,
    forecast: [null, null, null, null, 0.45, 0.55, 0.65, null, null, null],
    observed: [null, null, null, null, 0.4, 0.57, 0.7, null, null, null],
    count: [0, 0, 0, 5, 400, 700, 395, 0, 0, 0],
    brier: 0.241,
    brier_base: 0.248,
  },
  practice: {
    enough: { have: 2, need: 5, ok: false },
    beat_hold: 1,
    beat_strategy: 0,
    median_excess: null,
    p_value: null,
    forward_excess: null,
  },
  candidates: [{ id: 'b2', name: 'Forward B' }],
  compare: null,
  by_symbol: [],
};

function stub(evaluation: Evaluation) {
  const fetch = vi.fn<(url: string) => Promise<Response>>((url) => {
    const body = url.includes('compare=b2')
      ? {
          ...evaluation,
          compare: {
            id: 'b2',
            name: 'Forward B',
            enough: { have: 10, need: 60, ok: false },
            mine: null,
            theirs: null,
            mine_sharpe: null,
            theirs_sharpe: null,
            psr: null,
          },
        }
      : evaluation;
    return Promise.resolve(
      new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } }),
    );
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

describe('EvaluationTab (AG5)', () => {
  it('says where the record is in its band and what each statistic still needs', async () => {
    stub(EVALUATION);
    renderWithQuery(<EvaluationTab id="a1" />);
    expect(await screen.findByText(/Below the band after 62 final sessions/)).toBeInTheDocument();
    expect(screen.getByText(/Drawn from 740 daily returns/)).toBeInTheDocument();
    expect(screen.getAllByText('Not enough yet (10 of 60 daily returns)')).toHaveLength(2);
    expect(screen.getByText('Not enough yet (3 of 20 trades)')).toBeInTheDocument();
    expect(screen.getByText(/needs 20.00 months: about 19.50 more/)).toBeInTheDocument();
    expect(screen.getByText('Not enough yet (12 of 100 independent outcomes)')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Brier' }).closest('p')).toHaveTextContent(
      /^Brier 0.241 against 0.248/,
    );
    expect(screen.getByText('Not enough yet (62 of 63 sessions)')).toBeInTheDocument();
    expect(screen.getByText(/2 of 5 practice sessions/)).toBeInTheDocument();
  });

  it('judges no record under 60 sessions (BT4)', async () => {
    stub({ ...EVALUATION, sessions: 30, band: { ...EVALUATION.band, state: null } });
    renderWithQuery(<EvaluationTab id="a1" />);
    expect(await screen.findByText(/^Not judged yet: 30 of 60 final sessions/)).toBeInTheDocument();
  });

  it('compares with another forward record over the sessions both have', async () => {
    const fetch = stub(EVALUATION);
    renderWithQuery(<EvaluationTab id="a1" />);
    const select = await screen.findByLabelText('Compare with');
    fireEvent.change(select, { target: { value: 'b2' } });
    expect(
      await screen.findByText('Not enough yet (10 of 60 common sessions)'),
    ).toBeInTheDocument();
    expect(fetch.mock.calls.some(([url]) => url.endsWith('/agents/a1/evaluation?compare=b2'))).toBe(
      true,
    );
  });

  it('waits for its models’ records', async () => {
    stub({ ...EVALUATION, band: { status: 'computing', exact: false, returns: 0 } });
    renderWithQuery(<EvaluationTab id="a1" />);
    expect(await screen.findByText(/being walked again, once/)).toBeInTheDocument();
  });
});
