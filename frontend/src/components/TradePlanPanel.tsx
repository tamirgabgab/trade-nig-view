import { Target } from 'lucide-react';
import { useState } from 'react';

import { useTradePlan, type TradePlanQuery } from '../api/tradePlan.ts';
import { DEFAULT_UNIT_VOLATILITY } from '../api/unitVolatility.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { timeToLogical } from '../drawings/anchors.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { EmptyState } from './EmptyState.tsx';
import { Fold } from './Fold.tsx';
import { format } from './formatNumber.ts';
import { pct2 as pct, rMultiple as r } from './formatStats.ts';
import { useDebounced } from './lab/useDebounced.ts';
import { LearnLink } from './LearnLink.tsx';
import { NumberField } from './NumberField.tsx';
import styles from './ForecastPanel.module.css';
import { ReliabilityChart } from './ReliabilityChart.tsx';
import { Skeleton } from './Skeleton.tsx';
import { TradePlanHeat } from './TradePlanHeat.tsx';
import { UnitVolatilitySelect } from './UnitVolatilitySelect.tsx';
import { VerdictCard } from './VerdictCard.tsx';
import { tradePlanVerdict } from './verdicts.ts';
import { useChartCurrency } from './useChartCurrency.ts';

const MAX_HORIZON = 250;
/** The backend's bound on a drawing's account (a larger one could not be saved). */
const MAX_ACCOUNT = 1e12;
const ACTUAL: Record<string, string> = {
  target: 'hit the target',
  both: "touched both levels in one bar (OHLC cannot tell which came first; the bridge's mean R)",
  stop: 'hit the stop',
  neither: 'hit neither by the last bar',
  open: 'still running',
  not_filled: 'never reached the entry',
};

/**
 * The Trade plan tab: the selected (or last) Trade plan drawing's chances from the history's own
 * paths at today's volatility: fill, target, stop, the expected result, the position size, the EV
 * heat map and the calibration of past plans. Stops at the replay cursor. It opens on the expected
 * result (G2); the tables are folded under it.
 */
export function TradePlanPanel() {
  const drawings = useDrawingStore((s) => s.drawings);
  const selectedId = useDrawingStore((s) => s.selectedId);
  const update = useDrawingStore((s) => s.update);
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const currency = useChartCurrency();
  const adjusted = useChartStore((s) => s.adjusted);
  const bars = useChartDataStore((s) => s.data?.bars);
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const replaying = useReplayStore((s) => s.mode === 'on' && s.symbol === symbol);
  const cursor = useReplayStore((s) => s.cursor);
  const [volatility, setVolatility] = useState(DEFAULT_UNIT_VOLATILITY);
  const plans = drawings.filter((d) => d.type === 'trade_plan' && !d.hidden);
  const drawn = plans.find((d) => d.id === selectedId) ?? plans.at(-1);
  const [entry, target, stop] = drawn?.points ?? [];
  const times = bars?.map((b) => barSeconds(b.time)) ?? [];
  const h =
    entry === undefined || target === undefined || times.length === 0
      ? 0
      : Math.min(
          MAX_HORIZON,
          // The holding time is the box's width, whichever side of the entry the target is on.
          Math.max(
            1,
            Math.round(
              Math.abs(timeToLogical(times, target.time) - timeToLogical(times, entry.time)),
            ),
          ),
        );
  const query = useDebounced<TradePlanQuery | null>(
    entry === undefined || target === undefined || stop === undefined
      ? null
      : {
          symbol,
          interval,
          adjusted,
          time: entry.time,
          entry: entry.price,
          target: target.price,
          stop: stop.price,
          h,
          cursor: replaying && cursor !== null ? barSeconds(cursor) : null,
          volatility,
        },
    300,
  );
  const result = useTradePlan(query);
  const plan = result.data;

  if (drawn === undefined || entry === undefined || target === undefined || stop === undefined) {
    return (
      <EmptyState
        icon={<Target size={20} />}
        action={{
          label: 'Pick the Trade plan tool',
          onClick: () => {
            useDrawingStore.getState().setTool('trade_plan', 'measure-tools');
          },
        }}
      >
        Click the entry, the target (its time is the holding time) and the stop on the chart.
      </EmptyState>
    );
  }
  const account = drawn.props.account ?? 10_000;
  const riskPct = drawn.props.risk_pct ?? 1;
  const perShare = Math.abs(entry.price - stop.price);
  const shares = perShare > 0 ? Math.floor((account * riskPct) / 100 / perShare) : 0;
  const setProp = (name: 'account' | 'risk_pct', value: number) => {
    update(drawn.id, (d) => ({ ...d, props: { ...d.props, [name]: value } }));
  };
  const s = plan?.summary ?? null;
  const unit = plan === undefined ? null : plan.sigma * Math.sqrt(plan.h);
  const distance = (price: number) =>
    unit === null || unit <= 0 ? 0 : Math.abs(Math.log(price / entry.price)) / unit;

  return (
    <div className={styles.panel}>
      <div className={styles.settings}>
        <NumberField
          label="Account"
          kind="money"
          unit={currency}
          value={account}
          above={0}
          max={MAX_ACCOUNT}
          step={1000}
          onCommit={(v) => {
            setProp('account', v);
          }}
        />
        <NumberField
          label="Risk %"
          text="Risk"
          unit="%"
          value={riskPct}
          above={0}
          max={100}
          step={0.25}
          onCommit={(v) => {
            setProp('risk_pct', v);
          }}
        />
        <UnitVolatilitySelect value={volatility} onChange={setVolatility} />
      </div>
      <p className={`${styles.summary} ${styles.section}`}>
        {target.price > entry.price ? 'Long' : 'Short'} for {h} bars: {format(shares, 'count')}{' '}
        shares risk{' '}
        {format((account * riskPct) / 100, 'money', currency === undefined ? {} : { currency })} to
        the stop.
        {plan !== undefined && Math.abs(entry.price - plan.originClose) > 1e-9 * entry.price && (
          <>
            {' '}
            The entry is an order ({entry.price > plan.originClose ? 'above' : 'below'} the close of{' '}
            {format(plan.originClose, 'price', { decimals })}): it fills only if the price reaches
            it.
          </>
        )}
      </p>
      {result.isError ? (
        <p className={styles.empty} role="alert">
          No plan: {result.error.message}
        </p>
      ) : plan === undefined ? (
        <Skeleton label="Playing the plan on the history…" />
      ) : (
        <>
          <VerdictCard title="Trade plan" verdict={tradePlanVerdict(plan)} />
          {plan.actual !== null && (
            <p className={`${styles.summary} ${styles.section}`}>
              What happened: {ACTUAL[plan.actual]}
              {plan.actualR === null ? '' : ` (${r(plan.actualR)})`}.
            </p>
          )}
          <Fold id="trade_plan">
            <section className={styles.section} aria-label="Chances">
              <h3 className={styles.heading}>Chances ({s?.paths ?? 0} past paths)</h3>
              {s === null ? (
                <p className={styles.summary}>No past path reached the entry.</p>
              ) : (
                <table className={styles.table} aria-label="Plan chances">
                  <tbody>
                    <tr>
                      <th scope="row">Entry filled</th>
                      <td>{pct(s.pFill)}</td>
                    </tr>
                    <tr>
                      <th
                        scope="row"
                        title="Given the fill; the range gives every bar that touched both levels to the stop, then to the target"
                      >
                        Target first
                      </th>
                      <td>
                        {pct(s.pTarget)} ({pct(s.pTargetBounds[0])}–{pct(s.pTargetBounds[1])})
                      </td>
                    </tr>
                    <tr>
                      <th scope="row">Stop first</th>
                      <td>{pct(s.pStop)}</td>
                    </tr>
                    <tr>
                      <th scope="row">Neither by bar {plan.h}</th>
                      <td>{pct(s.pNeither)}</td>
                    </tr>
                    <tr>
                      <th scope="row">Mean bars to the exit</th>
                      <td>{format(s.bars, 'number')}</td>
                    </tr>
                    <tr>
                      <th scope="row">Expected result</th>
                      <td>
                        {r(s.evR)} ({pct(s.evReturn)})
                      </td>
                    </tr>
                    <tr>
                      <th scope="row" title="Gaps beyond the stop make it worse than -1R">
                        Loss when stopped
                      </th>
                      <td>{r(s.lossR)}</td>
                    </tr>
                    <tr>
                      <th
                        scope="row"
                        title="E[R] / E[R²]: the fraction of the account to risk, if the odds were exact"
                      >
                        Kelly
                      </th>
                      <td>{s.kelly === null || s.kelly <= 0 ? '0 (no edge)' : pct(s.kelly)}</td>
                    </tr>
                    <tr>
                      <th
                        scope="row"
                        title="Gambler's ruin with the history's drift, no time limit"
                      >
                        Brownian reference
                      </th>
                      <td>{pct(plan.reference)}</td>
                    </tr>
                  </tbody>
                </table>
              )}
            </section>
            <section className={styles.section} aria-label="Heat map">
              <h3 className={styles.heading}>Expected R by distance (× σ√h)</h3>
              <TradePlanHeat
                multiples={plan.multiples}
                heat={plan.heat}
                current={[distance(stop.price), distance(target.price)]}
              />
            </section>
            {plan.calibration !== null && (
              <section className={styles.section} aria-label="Calibration">
                <h3 className={styles.heading}>Calibration out of sample</h3>
                <ReliabilityChart calibration={plan.calibration} />
                <p className={styles.summary} data-digits>
                  Brier {format(plan.calibration.brier, 'stat')} against{' '}
                  {format(plan.calibration.brierBase, 'stat')} for the base rate (
                  {format(plan.calibration.n, 'count')} past plans).
                </p>
              </section>
            )}
          </Fold>
          <p className={`${styles.note} ${styles.section}`}>
            From past bars only (<LearnLink target="trade-plan">how it is measured</LearnLink>). A
            research tool, not investment advice.
          </p>
        </>
      )}
    </div>
  );
}
