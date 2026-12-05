import { fireEvent, screen } from '@testing-library/react';

import type { Reconciliation } from '../api/agents.ts';
import { renderWithQuery } from '../test/render.tsx';
import { ReconciliationTab } from './ReconciliationTab.tsx';

const ROW = {
  seq: 7,
  wall: '2026-11-04T21:16:00Z',
  kind: 'fill' as const,
  provisional: false,
  symbol: 'AAPL',
  action: 'entry',
  units: 120,
  price: 230.5,
};

const REPORT: Reconciliation = {
  made_at: '2026-11-13T23:00:00Z',
  cursor: 1_763_067_600,
  same: 9,
  differences: [
    {
      n: 1,
      what: 'changed',
      reason: 'revised',
      evidence: 'AAPL 1D 2026-11-04: the open read 230.5, final 228.2',
      bar: 1_762_214_400,
      journal: ROW,
      final: { ...ROW, price: 228.2 },
    },
    {
      n: 2,
      what: 'journal_only',
      reason: 'revised',
      follows: 1,
      evidence: 'follows #1',
      bar: 1_762_300_800,
      journal: { ...ROW, seq: 9, symbol: 'MSFT', action: 'exit' },
    },
    { n: 3, what: 'final_only', reason: 'unexplained', evidence: '', final: ROW },
  ],
  consequences: 1,
  unexplained: 1,
  fills: [
    {
      strategy: 's',
      symbol: 'AAPL',
      interval: '1D',
      bar_time: 1_762_214_400,
      action: 'entry',
      buy: true,
      kind: 'open',
      price: 228.2,
      assumed: 1,
      moment: 1_762_266_601,
      quote: 228.3,
      shortfall: 4.38,
      auction: 228.25,
      auction_shortfall: 2.19,
      checked: true,
    },
  ],
  limits: [
    {
      strategy: 's',
      symbol: 'MSFT',
      interval: '1D',
      placed: 1_762_214_400,
      buy: true,
      price: 500,
      ended: 'filled',
      bars: 2,
      verdict: 'through',
      beyond: 1200,
    },
  ],
  costs: {
    profile: 'position',
    needs: 20,
    rows: [
      {
        kind: 'open',
        fills: 1,
        assumed: 1,
        measured: 5.38,
        median: 5.38,
        auction: 2.19,
        auction_fills: 1,
      },
    ],
    proposed: null,
  },
  tape: true,
};

function stub(report: Reconciliation | null) {
  const fetch = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>((url, init) => {
    const body =
      url.includes('/reconcile') && init?.method === 'POST'
        ? REPORT
        : url.includes('/reconcile')
          ? report
          : [];
    return Promise.resolve(
      new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } }),
    );
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

const when = (t: number) => `bar ${String(t)}`;

describe('ReconciliationTab (AG3)', () => {
  it('shows each difference with its reason, the fills against SIP and the costs', async () => {
    stub(REPORT);
    renderWithQuery(<ReconciliationTab id="a1" when={when} />);
    const differences = await screen.findByRole('table', { name: 'Differences' });
    const rows = differences.querySelectorAll('tbody tr');
    expect([...rows].map((r) => r.querySelectorAll('td')[3]?.textContent)).toEqual([
      'Provisional bar revised',
      'Provisional bar revised (follows #1)',
      'Unexplained',
    ]);
    expect(rows[0]).toHaveTextContent('filled (entry) 120 shares at 230.50');
    expect(rows[0]).toHaveTextContent('filled (entry) 120 shares at 228.20');
    const summary = screen.getByText(/9 the same, 3 different/);
    // The unexplained one has no cause of its own.
    expect(summary).toHaveTextContent(
      '(1 with a cause of their own, 1 following one), 1 unexplained',
    );
    const fills = screen.getByRole('table', { name: 'Fill realism' });
    expect(fills).toHaveTextContent('+4.38 bps');
    expect(fills).toHaveTextContent('+2.19 bps');
    expect(screen.getByRole('table', { name: 'Limit orders on the tape' })).toHaveTextContent(
      'Traded through',
    );
    const costs = screen.getByRole('region', { name: 'Costs' });
    expect(costs).toHaveTextContent(
      'Slippage at the open: assumed 1.00 bps, measured 5.38 bps (mean of 1 fills, median 5.38 bps)',
    );
    expect(costs).toHaveTextContent('A proposal needs 20 fills');
    expect(costs).not.toHaveTextContent('Proposed');
  });

  it('says when nothing was reconciled yet, and Reconcile now shows the report', async () => {
    const fetch = stub(null);
    renderWithQuery(<ReconciliationTab id="a1" when={when} />);
    expect(await screen.findByText('Not reconciled yet: press Reconcile now.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Reconcile now' }));
    await screen.findByRole('table', { name: 'Differences' });
    const post = fetch.mock.calls.find((call) => call[1]?.method === 'POST');
    expect(post?.[0]).toContain('/api/agents/a1/reconcile');
  });

  it('a proposal names the profile and changes nothing; no SIP access is said', async () => {
    stub({ ...REPORT, tape: false, costs: { ...REPORT.costs, proposed: 3.25 } });
    renderWithQuery(<ReconciliationTab id="a1" when={when} />);
    const costs = await screen.findByRole('region', { name: 'Costs' });
    expect(costs).toHaveTextContent('Proposed: slippage 3.25 bps for position.');
    expect(costs).toHaveTextContent('Nothing changes until you edit');
    expect(screen.getByText(/No SIP access/)).toBeInTheDocument();
  });
});
