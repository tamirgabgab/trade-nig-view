import { useState } from 'react';

import type { BacktestResult } from '../api/backtest.ts';
import panel from './BacktestPanel.module.css';
import { DrawdownPeriods } from './DrawdownPeriods.tsx';
import f from './ForecastPanel.module.css';
import { format, formatFraction } from './formatNumber.ts';
import { RollingChart } from './RollingChart.tsx';
import styles from './RiskOverTime.module.css';
import { SegmentedControl } from './SegmentedControl.tsx';

type Window = '63' | '126' | '252';
const WINDOWS = [
  { value: '63', label: '63', title: '63 sessions, about a quarter' },
  { value: '126', label: '126', title: '126 sessions, about half a year' },
  { value: '252', label: '252', title: '252 sessions, about a year' },
] as const;

const ratio = (v: number) => format(v, 'ratio');

/**
 * The results panel's Risk over time tab (XY1, ADR 0172): the deepest periods under water of the
 * strategy and of buy-and-hold, then the Sharpe, the volatility and the beta over a rolling window
 * of sessions (63, 126 or 252), each a year's rate by Settings › Calculations.
 */
export function RiskOverTime({ data, zone }: { data: BacktestResult; zone: string }) {
  const [chosen, setChosen] = useState<Window>('63');
  const rolling = data.rolling;
  const window = rolling?.windows.find((w) => String(w.window) === chosen);
  const sessions = rolling?.days.length ?? 0;
  return (
    <>
      <div className={panel.columns}>
        <DrawdownPeriods label="Strategy" periods={data.drawdowns.strategy} zone={zone} />
        <DrawdownPeriods label="Buy & hold" periods={data.drawdowns.buyAndHold} zone={zone} />
      </div>
      <div className={styles.head}>
        <span className={f.note}>Rolling window</span>
        <SegmentedControl
          label="Rolling window"
          options={WINDOWS}
          value={chosen}
          onChange={setChosen}
        />
        <span className={f.note}>sessions</span>
      </div>
      {rolling === null || window === undefined ? (
        <p className={f.note}>Weekly and monthly bars have no sessions to roll over.</p>
      ) : sessions < window.window ? (
        <p className={f.note}>
          The window needs {format(window.window, 'count')} sessions; the run has{' '}
          {format(sessions, 'count')}.
        </p>
      ) : (
        <>
          <RollingChart
            title={`Rolling Sharpe (${chosen} sessions)`}
            days={rolling.days}
            lines={[
              { label: 'Strategy', values: window.sharpe, look: 'strategy' },
              { label: 'Buy & hold', values: window.buy_and_hold_sharpe, look: 'held' },
            ]}
            reference={0}
            tick={ratio}
          />
          <RollingChart
            title={`Rolling volatility (${chosen} sessions)`}
            days={rolling.days}
            lines={[
              { label: 'Strategy', values: window.volatility, look: 'strategy' },
              { label: 'Buy & hold', values: window.buy_and_hold_volatility, look: 'held' },
            ]}
            reference={null}
            tick={formatFraction}
          />
          <RollingChart
            title={`Rolling beta to buy & hold (${chosen} sessions)`}
            days={rolling.days}
            lines={[{ label: 'Strategy', values: window.beta, look: 'strategy' }]}
            reference={1}
            tick={ratio}
          />
        </>
      )}
    </>
  );
}
