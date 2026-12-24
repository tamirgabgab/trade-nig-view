import { render } from '@testing-library/react';
import type { ReactElement } from 'react';

import { parseScenario, parseWithdraw, type RatesPoint } from '../../api/planner.ts';
import type { MacroHistory } from '../../api/markets.ts';
import { RollingSharpe } from '../../agents/RollingSharpe.tsx';
import { MacroChart } from '../../markets/MacroChart.tsx';
import { PlannerBandChart } from '../../planner/PlannerBandChart.tsx';
import { PlannerLeadChart } from '../../planner/PlannerLeadChart.tsx';
import { PlannerLinesChart } from '../../planner/PlannerLinesChart.tsx';
import { PlannerRatesChart } from '../../planner/PlannerRatesChart.tsx';
import { PlannerWithdrawChart } from '../../planner/PlannerWithdrawChart.tsx';
import { PlannerWorthChart } from '../../planner/PlannerWorthChart.tsx';
import { FrontierChart } from '../../research/FrontierChart.tsx';
import { LineChart } from '../../research/LineChart.tsx';
import { SCENARIO_RESULT } from '../../test/plannerCompareBody.ts';
import { WITHDRAW_HOME_RESULT } from '../../test/plannerWithdrawBody.ts';
import { EquityChart } from '../EquityChart.tsx';
import { RollingChart } from '../RollingChart.tsx';

const PLAN = [
  ['2015-01-15', 100_000],
  ['2018-01-15', 140_000],
  ['2025-01-15', 320_000],
] as const;

/**
 * UT6's guard that no number moved: each page chart's words (its accessible name, its readout and
 * every tick and label it writes) on fixed data, as they were before the charts moved onto the
 * kit. Positions may move (the axis takes its widest label), the values and their text may not.
 */
function words(element: ReactElement): string[] {
  const { container, unmount } = render(element);
  const svg = container.querySelector('svg[role="img"]');
  const out = [
    `label: ${svg?.getAttribute('aria-label') ?? ''}`,
    `readout: ${(container.querySelector('[class*="macroRead"]') ?? container.querySelector('[class*="readout"]'))?.textContent ?? ''}`,
    // Sorted: the words drawn, not the order they are drawn in (the axes move under the marks).
    ...[...(svg?.querySelectorAll('text, title') ?? [])].map((t) => t.textContent).sort(),
  ];
  unmount();
  return out;
}

const SCENARIO = parseScenario(SCENARIO_RESULT);
const DAYS = ['2026-01-02', '2026-01-05', '2026-01-06', '2026-01-07', '2026-01-08'];
const MACRO: MacroHistory = {
  id: 'boi_rate',
  name: 'Bank of Israel rate',
  unit: '%',
  shape: 'steps',
  note: 'From the Bank of Israel.',
  stale: false,
  error: null,
  points: [
    { date: '2023-01-02', value: 3.75 },
    { date: '2023-05-22', value: 4.75 },
    { date: '2024-01-01', value: 4.5 },
  ],
};
const RATES: RatesPoint[] = [
  { date: '2015-01-15', rate_pct: 4.5, cpi: 100, history_rate_pct: 0.1, history_cpi: 100 },
  { date: '2016-01-15', rate_pct: 4.5, cpi: 102, history_rate_pct: 0.1, history_cpi: 99.5 },
  { date: '2017-01-15', rate_pct: 4, cpi: 104.5, history_rate_pct: null, history_cpi: null },
];

const CHARTS: [string, () => ReactElement][] = [
  [
    'LineChart',
    () => (
      <LineChart
        time={DAYS}
        lines={[
          { name: 'AAPL', values: [100, 102, null, 101, 105] },
          { name: 'SPY', values: [100, 101, 101.5, 100.5, 102] },
        ]}
        label="Relative strength"
        title="Relative strength"
        level={100}
        readout={(i) => `Day ${String(i)}`}
        band={{ low: [99, 99, 99, 99, 99], high: [106, 106, 106, 106, 106] }}
      />
    ),
  ],
  [
    'EquityChart',
    () => (
      <EquityChart
        time={DAYS}
        equity={[10_000, 10_400, 9_800, 10_900, 11_200]}
        held={[10_000, 10_100, 10_050, 10_300, 10_250]}
        split="2026-01-06"
        capital={10_000}
        height={260}
        zone="America/New_York"
        periods={[{ start_index: 1, end_index: 3, depth: -0.0577, recovery: 3 } as never]}
      />
    ),
  ],
  [
    'RollingChart',
    () => (
      <RollingChart
        title="Rolling Sharpe"
        days={DAYS}
        lines={[
          { label: 'Strategy', values: [null, 0.4, 0.9, 1.2, 1.1], look: 'strategy' },
          { label: 'Buy & hold', values: [null, 0.2, 0.3, 0.1, 0.25], look: 'held' },
        ]}
        reference={0}
        tick={(v) => v.toString()}
      />
    ),
  ],
  ['RollingSharpe', () => <RollingSharpe values={[0.5, 0.8, 1.4, 1.1, 0.9]} reference={1.2} />],
  ['MacroChart', () => <MacroChart series={MACRO} start="2023-01-01" end="2024-06-30" />],
  [
    'PlannerLeadChart',
    () => (
      <PlannerLeadChart
        points={SCENARIO.average.points}
        lead={SCENARIO.lead}
        names={['Apartment', 'Market']}
        discount={0.1}
      />
    ),
  ],
  [
    'PlannerWorthChart',
    () => <PlannerWorthChart paths={SCENARIO.paths} names={['Apartment', 'Market']} />,
  ],
  [
    'PlannerLinesChart',
    () => (
      <PlannerLinesChart
        title="The account along the plan"
        lines={[
          { name: 'Value', path: PLAN.map(([date, value]) => ({ date, value })) },
          { name: 'Deposited', path: PLAN.map(([date]) => ({ date, value: 100_000 })) },
          {
            name: 'Value, real',
            path: PLAN.map(([date, value]) => ({ date, value: value * 0.9 })),
          },
        ]}
      />
    ),
  ],
  [
    'PlannerBandChart',
    () => (
      <PlannerBandChart
        label="Income by year"
        points={[0, 1, 2, 3].map((year) => ({
          year,
          value: 1000 + year * 100,
          bands: [[800 + year * 50, 1300 + year * 150] as const],
        }))}
        format={(v) => `${v.toString()} ₪`}
        legend={['Median', '10 to 90%']}
        marker={2}
        reference={{ value: 1200, label: 'Target' }}
      />
    ),
  ],
  [
    'PlannerWithdrawChart',
    () => (
      <PlannerWithdrawChart
        rows={parseWithdraw(WITHDRAW_HOME_RESULT).rows}
        real={false}
        depleted={null}
        home
      />
    ),
  ],
  ['PlannerRatesChart', () => <PlannerRatesChart points={RATES} series="cpi" />],
  [
    'FrontierChart',
    () => (
      <FrontierChart
        vol={[0.1, 0.12, 0.16, 0.22]}
        mean={[0.04, 0.06, 0.08, 0.1]}
        marks={[{ name: 'Yours', vol: 0.15, mean: 0.06 }]}
        label="Efficient frontier"
      />
    ),
  ],
];

describe.each(CHARTS)('%s keeps every word it wrote (UT6)', (name, chart) => {
  it('on fixed data', () => {
    expect(words(chart())).toMatchSnapshot(name);
  });
});
