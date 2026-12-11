import { render, screen } from '@testing-library/react';

import type { PlanSummary } from '../api/tradePlan.ts';
import { ChancesTable } from './ChancesTable.tsx';

const ALL: PlanSummary = {
  paths: 205,
  pFill: 1,
  pTarget: 0.4,
  pStop: 0.5,
  pNeither: 0.1,
  pTargetBounds: [0.38, 0.41],
  bars: 6.5,
  evR: 0.1,
  evReturn: 0.001,
  lossR: -1.02,
  kelly: 0.05,
  pFlat: 0.2,
  flatFan: [99, 100, 101],
};

it('says why the recent window has no numbers (DT17, A6)', () => {
  render(
    <ChancesTable
      h={12}
      reference={0.4}
      decimals={2}
      all={ALL}
      recent={{ label: 'Since 2026-10-01', s: null, why: 'no path reached the entry' }}
    />,
  );
  expect(screen.getAllByText('no path reached the entry').length).toBeGreaterThan(0);
  expect(screen.queryByText('too few')).toBeNull();
});

it('shows the flat-by fan as prices and as % from the entry (DT17, A8)', () => {
  render(
    <ChancesTable
      h={12}
      reference={0.4}
      decimals={2}
      all={ALL}
      entry={100}
      recent={{ label: 'Since', s: ALL, why: null }}
    />,
  );
  expect(screen.getAllByText('99.00 (−1.00%)').length).toBe(2);
  expect(screen.getAllByText('101.00 (+1.00%)').length).toBe(2);
});
