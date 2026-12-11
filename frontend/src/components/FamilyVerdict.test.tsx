import { render, screen } from '@testing-library/react';

import { FamilySummary } from './FamilySummary.tsx';
import type { FamilyTests } from './familyText.ts';
import { FamilyVerdict } from './FamilyVerdict.tsx';

const ROW = { t: 3.4, p: 0.0012, q: 0.0123, survives: true, fdr: true, hlz: true };

const TESTS: FamilyTests = {
  benchmark: 'buy_and_hold',
  params: { q: 0.1, method: 'bh', alpha: 0.05, block_days: 21, draws: 1000, seed: 0 },
  bars: 2520,
  block_bars: 21,
  tested: 4,
  survivors: 1,
  discoveries: 2,
  spa_lower: 0.0123,
  spa_consistent: 0.0234,
  spa_upper: 0.0456,
  rows: [ROW, null],
};

describe('the tests on a family in words (QB3)', () => {
  it('names the verdict in words, its q and p as statistics, and the t > 3 note', () => {
    const { container } = render(<FamilyVerdict row={ROW} />);
    expect(container.textContent).toBe('Survives the family (q 0.012, p 0.001, t above 3)');
    expect(container.querySelector('[data-digits]')).not.toBeNull();
    render(<FamilyVerdict row={{ ...ROW, survives: false, hlz: false }} />);
    expect(screen.getByText('Does not survive the family (q 0.012, p 0.001)')).toBeVisible();
    render(<FamilyVerdict row={null} />);
    expect(screen.getByText('Not tested')).toBeVisible();
  });

  it('sums the family up: survivors, discoveries and the SPA p-values, a candidate', () => {
    render(<FamilySummary f={TESTS} />);
    const p = screen.getByLabelText('Tests on the family against buy-and-hold');
    expect(p).toHaveAttribute('data-digits');
    expect(p.textContent).toContain('1 of 4 distinct candidates survive it');
    expect(p.textContent).toContain('2 are discoveries at a false discovery rate of 10.00%');
    expect(p.textContent).toContain("0.023 (lower 0.012, White's Reality Check 0.046)");
    expect(p.textContent).toContain('a candidate to study, not a proven edge');
    expect(p.textContent).not.toMatch(/\bbuy\b(?!-and-hold)/);
  });
});
