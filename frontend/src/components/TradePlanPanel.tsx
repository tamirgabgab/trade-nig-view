import { Target } from 'lucide-react';
import { useState, type ReactNode } from 'react';

import { isIntraday } from '../api/bars.ts';
import { useTradePlan, type PlanSummary, type TradePlanQuery } from '../api/tradePlan.ts';
import { DEFAULT_UNIT_VOLATILITY } from '../api/unitVolatility.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { EmptyState } from './EmptyState.tsx';
import { ExitRulesForm } from './ExitRulesForm.tsx';
import { flatByOf } from './exitRulesView.ts';
import { formatBarTime } from './formatClock.ts';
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
import { useDrawnPlan } from './useDrawnPlan.ts';
import { tradePlanVerdict } from './verdicts.ts';
import { useChartCurrency } from './useChartCurrency.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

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

/** A row of the Chances table: its label, its tooltip and its cell of one summary. */
type ChanceRow = readonly [string, string | undefined, (s: PlanSummary) => ReactNode];

/**
 * The Trade plan tab: the selected (or last) Trade plan drawing's chances from the history's own
 * paths at today's volatility: fill, target, stop, the expected result, the position size, the EV
 * heat map and the calibration of past plans. Stops at the replay cursor. It opens on the expected
 * result (G2); the tables are folded under it.
 */
export function TradePlanPanel() {
  const update = useDrawingStore((s) => s.update);
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const currency = useChartCurrency();
  const adjusted = useChartStore((s) => s.adjusted);
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const [volatility, setVolatility] = useState(DEFAULT_UNIT_VOLATILITY);
  const [sameTime, setSameTime] = useState(false);
  const clock = useSettingsStore((s) => s.sessionClock);
  const recentDays = useSettingsStore((s) => s.setupHistory.recent_days_intraday);
  const zone = useDisplayTimeZone();
  const intraday = isIntraday(interval);
  const { drawn, entry, target, stop, h, cursor } = useDrawnPlan();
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
          cursor,
          volatility,
          // DT2: paths from the same time of day, each to its flat-by (intraday bars only).
          clock: sameTime && intraday ? { k: clock.k, flatBy: flatByOf(clock), recentDays } : null,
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
        <label
          className={styles.field}
          title={intraday ? undefined : 'Intraday bars only: a session has a time of day'}
        >
          <input
            type="checkbox"
            checked={sameTime && intraday}
            disabled={!intraday}
            onChange={(event) => {
              setSameTime(event.target.checked);
            }}
          />
          Same time of day{intraday ? '' : ' (intraday bars only)'}
        </label>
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
              {plan.clock !== null && (
                <p className={styles.summary}>
                  Same time of day: paths that started within ±{format(plan.clock.k, 'count')} bars
                  of the entry’s place in its session, each closed at its session’s flat-by. This
                  one’s is {formatBarTime(plan.clock.flatTime, zone)},{' '}
                  {format(plan.clock.barsLeft, 'count')} bars after the entry.
                </p>
              )}
              {s === null ? (
                <p className={styles.summary}>No past path reached the entry.</p>
              ) : (
                <ChancesTable
                  rows={chanceRows(plan.h, plan.reference, plan.clock !== null, (x) =>
                    format(x, 'price', { decimals }),
                  )}
                  all={s}
                  recent={
                    plan.clock === null
                      ? undefined
                      : {
                          label: `Since ${formatBarTime(plan.clock.recentFrom, zone)}`,
                          s: plan.clock.recent,
                        }
                  }
                />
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
                {plan.clock !== null && (
                  <p className={styles.summary}>
                    The calibration is of the plain plan (every window, no flat-by), as without Same
                    time of day.
                  </p>
                )}
                <p className={styles.summary} data-digits>
                  Brier {format(plan.calibration.brier, 'stat')} against{' '}
                  {format(plan.calibration.brierBase, 'stat')} for the base rate (
                  {format(plan.calibration.n, 'count')} past plans).
                </p>
              </section>
            )}
          </Fold>
          <ExitRulesForm
            drawn={drawn}
            entry={entry}
            target={target}
            stop={stop}
            symbol={symbol}
            interval={interval}
            adjusted={adjusted}
            cursor={cursor}
            decimals={decimals}
          />
          <p className={`${styles.note} ${styles.section}`}>
            From past bars only (<LearnLink target="trade-plan">how it is measured</LearnLink>). A
            research tool, not investment advice.
          </p>
        </>
      )}
    </div>
  );
}

/** The Chances table's rows; with the session clock, the paths still open at flat-by and their
 *  price then (5 %, median, 95 %). */
function chanceRows(
  h: number,
  reference: number | null,
  clock: boolean,
  price: (x: number) => string,
): ChanceRow[] {
  const rows: ChanceRow[] = [
    ['Entry filled', undefined, (s) => pct(s.pFill)],
    [
      'Target first',
      'Given the fill; the range gives every bar that touched both levels to the stop, then to the target',
      (s) => `${pct(s.pTarget)} (${pct(s.pTargetBounds[0])}–${pct(s.pTargetBounds[1])})`,
    ],
    ['Stop first', undefined, (s) => pct(s.pStop)],
    [`Neither by bar ${h}`, undefined, (s) => pct(s.pNeither)],
  ];
  if (clock) {
    const fan = (i: number) => (s: PlanSummary) => {
      const x = s.flatFan?.[i];
      return x === undefined ? '–' : price(x);
    };
    rows.push(
      [
        'Still open at flat-by',
        'Given the fill: closed at flat-by, wherever the price was',
        (s) => pct(s.pFlat),
      ],
      ['Price at flat-by, 5%', 'Of the paths still open at flat-by', fan(0)],
      ['Price at flat-by, median', undefined, fan(1)],
      ['Price at flat-by, 95%', undefined, fan(2)],
    );
  }
  rows.push(
    ['Mean bars to the exit', undefined, (s) => format(s.bars, 'number')],
    ['Expected result', undefined, (s) => `${r(s.evR)} (${pct(s.evReturn)})`],
    ['Loss when stopped', 'Gaps beyond the stop make it worse than -1R', (s) => r(s.lossR)],
    [
      'Kelly',
      'E[R] / E[R²]: the fraction of the account to risk, if the odds were exact',
      (s) => (s.kelly === null || s.kelly <= 0 ? '0 (no edge)' : pct(s.kelly)),
    ],
    [
      'Brownian reference',
      "Gambler's ruin with the history's drift, no time limit",
      () => pct(reference),
    ],
  );
  return rows;
}

/** The plan's chances: one column, or all history beside the recent window (DT2). */
function ChancesTable({
  rows,
  all,
  recent,
}: {
  rows: ChanceRow[];
  all: PlanSummary;
  recent?: { label: string; s: PlanSummary | null } | undefined;
}) {
  return (
    <table className={styles.table} aria-label="Plan chances">
      {recent !== undefined && (
        <thead>
          <tr>
            <th scope="col">Chance</th>
            <th scope="col">All history</th>
            <th scope="col">{recent.label}</th>
          </tr>
        </thead>
      )}
      <tbody>
        {rows.map(([label, title, cell]) => (
          <tr key={label}>
            <th scope="row" title={title}>
              {label}
            </th>
            <td>{cell(all)}</td>
            {recent !== undefined && <td>{recent.s === null ? 'too few' : cell(recent.s)}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
