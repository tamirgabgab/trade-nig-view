import { Target } from 'lucide-react';
import { useState } from 'react';

import { isIntraday } from '../api/bars.ts';
import { useTradePlan, type TradePlanQuery } from '../api/tradePlan.ts';
import { DEFAULT_UNIT_VOLATILITY } from '../api/unitVolatility.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useSameTimeStore } from '../store/sameTimeStore.ts';
import { TRADE_PLAN_DEFAULTS } from '../store/myDefaultsStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { EmptyState } from './EmptyState.tsx';
import { AlertMyPlan } from './AlertMyPlan.tsx';
import { ChancesTable } from './ChancesTable.tsx';
import { EarningsWarning } from './EarningsWarning.tsx';
import { ExitRulesForm } from './ExitRulesForm.tsx';
import { flatByOf } from './exitRulesView.ts';
import { formatBarTime } from './formatClock.ts';
import { Fold } from './Fold.tsx';
import { format } from './formatNumber.ts';
import { rMultiple as r } from './formatStats.ts';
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
import { MyDefaultButtons } from './MyDefaultButtons.tsx';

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
 * result (G2); the tables are folded under it. `embedded` (the Desk's history step, DT14) leaves
 * out what the Desk's other steps show: the plan's alerts, the earnings warning and the exit rules.
 */
export function TradePlanPanel({ embedded = false }: { embedded?: boolean }) {
  const update = useDrawingStore((s) => s.update);
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const currency = useChartCurrency();
  const adjusted = useChartStore((s) => s.adjusted);
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const [volatility, setVolatility] = useState(DEFAULT_UNIT_VOLATILITY);
  const sameTime = useSameTimeStore((s) => s.on);
  const setSameTime = useSameTimeStore((s) => s.set);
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
  const account = drawn.props.account ?? TRADE_PLAN_DEFAULTS.account;
  const riskPct = drawn.props.risk_pct ?? TRADE_PLAN_DEFAULTS.risk_pct;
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
        <MyDefaultButtons form="trade_plan" values={{ account, risk_pct: riskPct }} />
        <UnitVolatilitySelect value={volatility} onChange={setVolatility} />
        <label
          className={styles.check}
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
        {target.price > entry.price ? 'Long' : 'Short'} for {format(h, 'count')} bars:{' '}
        {format(shares, 'count', { yours: true })} shares risk{' '}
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
      {!embedded && (
        <>
          <div className={styles.section}>
            <AlertMyPlan
              symbol={symbol}
              entry={entry}
              target={target}
              stop={stop}
              decimals={decimals}
            />
          </div>
          <EarningsWarning />
        </>
      )}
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
                  h={plan.h}
                  reference={plan.reference}
                  decimals={decimals}
                  entry={entry.price}
                  all={s}
                  recent={
                    plan.clock === null
                      ? undefined
                      : {
                          label: `Since ${formatBarTime(plan.clock.recentFrom, zone)}`,
                          s: plan.clock.recent,
                          why: plan.clock.recentWhy,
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
        </>
      )}
      {!embedded && (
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
      )}
      {plan !== undefined && !result.isError && (
        <p className={`${styles.note} ${styles.section}`}>
          From past bars only (<LearnLink target="trade-plan">how it is measured</LearnLink>). A
          research tool, not investment advice.
        </p>
      )}
    </div>
  );
}
