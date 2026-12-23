import { History } from 'lucide-react';
import { useEffect, useState } from 'react';

import {
  runSetupHistory,
  type SetupDefaults,
  type SetupGroup,
  type SetupHistory,
  type SetupHistoryRequest,
  type SetupSpec,
} from '../api/setupHistory.ts';
import { isIntraday } from '../api/bars.ts';
import { useStrategyCatalog } from '../api/strategies.ts';
import { useSharedRun } from '../api/useSharedRun.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { Button } from './Button.tsx';
import { EmptyState } from './EmptyState.tsx';
import { flatByOf } from './exitRulesView.ts';
import { Fold } from './Fold.tsx';
import styles from './ForecastPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { format } from './formatNumber.ts';
import { pct2 as pct, rMultiple as r } from './formatStats.ts';
import { LearnLink } from './LearnLink.tsx';
import { MyDefaultButtons } from './MyDefaultButtons.tsx';
import { NumberField } from './NumberField.tsx';
import { SETUP_DEFAULTS, SETUPS, SPREADS, setupHistoryVerdict } from './setupHistoryView.ts';
import { edgeOf } from './sizingView.ts';
import { Skeleton } from './Skeleton.tsx';
import { symbolName } from './symbolName.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { useDrawnPlan } from './useDrawnPlan.ts';
import { VerdictCard } from './VerdictCard.tsx';

const REGIMES = [
  [1, 'Trend'],
  [0, 'Random'],
  [-1, 'Reversion'],
] as const;
const OUTCOMES: Record<SetupHistory['firings'][number]['outcome'], string> = {
  target: 'Target',
  stop: 'Stop',
  both: 'Both (stop)',
  neither: 'Neither',
};

const EXCURSION_GROUPS: Record<SetupHistory['excursions'][number]['group'], string> = {
  all: 'All',
  winners: 'Winners',
  losers: 'Losers',
};

/** One row of the samples' table: n, hit rate, break-even, mean R gross and net. */
function Row({ name, g }: { name: string; g: SetupGroup }) {
  return (
    <tr>
      <th scope="row">{name}</th>
      <td>{format(g.n, 'count')}</td>
      <td>{pct(g.hit)}</td>
      <td>{pct(g.break_even)}</td>
      <td>{r(g.mean_gross)}</td>
      <td>{r(g.mean_net)}</td>
    </tr>
  );
}

/**
 * The Trade plan's History tab (DT1, ADR 0122): every past firing of a setup (an opening-range
 * breakout, a close crossing a level, a strategy's entries) played to the drawing's target, stop
 * and horizon, in R gross and net of costs; the verdict reads the net R against its break-even and
 * against a random bar. Run adds the configuration to the symbol's count of tries.
 */
export function SetupHistoryPanel() {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const adjusted = useChartStore((s) => s.adjusted);
  const knobs = useSettingsStore((s) => s.setupHistory);
  const clock = useSettingsStore((s) => s.sessionClock);
  const exits = useSettingsStore((s) => s.exits);
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const lastBar = useChartDataStore((s) => s.data?.bars.at(-1)?.time);
  const { drawn, entry, target, stop, h, cursor } = useDrawnPlan();
  const catalog = useStrategyCatalog().data;
  const mine = useMyDefaults((s) => s.setup_history);
  const [form, setForm] = useState<SetupDefaults>(mine ?? SETUP_DEFAULTS);
  const [seen, setSeen] = useState(mine);
  if (seen !== mine) {
    // My default changed (read from the server, edited in Settings, reset here): the form follows.
    setSeen(mine);
    setForm(mine ?? SETUP_DEFAULTS);
  }
  const [level, setLevel] = useState<number | null>(null);
  const [levelOf, setLevelOf] = useState(symbol);
  if (levelOf !== symbol) {
    // A level is a price on one symbol: another symbol starts again from its drawing's entry.
    setLevelOf(symbol);
    setLevel(null);
  }
  const [strategy, setStrategy] = useState('');
  const setMinutes = useSetupRun((s) => s.setMinutes);
  useEffect(() => {
    // The Plan tab's opening-range stop reads this form's range (DT3).
    setMinutes(form.minutes);
  }, [form.minutes, setMinutes]);
  // The level starts at the drawing's entry, on the symbol's tick.
  const tick = 10 ** decimals;
  const levelAt = level ?? Math.round((entry?.price ?? 0) * tick) / tick;
  // An opening range needs sessions: on daily and longer bars the level stands in for it.
  const intraday = isIntraday(interval);
  const kind = form.setup === 'orb' && !intraday ? 'level' : form.setup;
  const strategies = [
    ...(catalog?.saved ?? []).map((s) => [`saved:${s.name}`, s.name] as const),
    ...(catalog?.python ?? []).map((p) => [`python:${p.module}`, `${p.module}.py`] as const),
  ];
  const picked = strategy === '' ? (strategies[0]?.[0] ?? '') : strategy;
  const [source, name] = picked.split(/:(.*)/s);
  const setup: SetupSpec = {
    kind,
    minutes: form.minutes,
    level: kind === 'level' ? levelAt : null,
    strategy:
      kind === 'strategy' && name !== undefined && name !== ''
        ? { source: source === 'python' ? 'python' : 'saved', name }
        : null,
  };
  const setupKey = JSON.stringify(setup);
  useEffect(() => {
    // The Odds tab's setup input reads this form's setup (DT11).
    useSetupRun.getState().setSetup(JSON.parse(setupKey) as SetupSpec);
  }, [setupKey]);
  const run = useSharedRun(
    'setup-history',
    // The drawing the Run was sent for, whichever is selected when it answers.
    ({ request }: { id: string; bar: string | number | undefined; request: SetupHistoryRequest }) =>
      runSetupHistory(request),
    (data, { id, bar, request: sent }) => {
      useSetupRun.getState().setRun(id, {
        symbol: sent.symbol,
        interval: sent.interval,
        entry: sent.entry,
        stop: sent.stop,
        target: sent.target,
        levels: data.exit_levels,
        edge: edgeOf(data),
        bar,
      });
    },
  );

  if (entry === undefined || target === undefined || stop === undefined) {
    return (
      <EmptyState
        icon={<History size={20} />}
        action={{
          label: 'Pick the Trade plan tool',
          onClick: () => {
            useDrawingStore.getState().setTool('trade_plan', 'measure-tools');
          },
        }}
      >
        Draw a Trade plan first: its target, stop and holding time are what every past firing is
        played to.
      </EmptyState>
    );
  }
  const edit = (change: Partial<SetupDefaults>) => {
    setForm((f) => ({ ...f, ...change }));
  };
  const request: SetupHistoryRequest = {
    symbol,
    interval,
    adjusted,
    time: entry.time,
    entry: entry.price,
    target: target.price,
    stop: stop.price,
    h,
    cursor,
    setup,
    cost_pct: form.cost_pct,
    slippage_bps: form.slippage_bps,
    spread: form.spread,
    settings: knobs,
    // DT2: the user's flat-by (null: the close); DT3: the exit levels' percentiles.
    flat_by: intraday ? flatByOf(clock) : null,
    exit_quantiles: [exits.stop_mae_pct / 100, exits.target_mfe_pct / 100],
  };
  const ran = run.variables?.request;
  const stale = ran !== undefined && JSON.stringify(ran) !== JSON.stringify(request);
  const history = run.data;

  return (
    <div className={styles.panel}>
      <div className={styles.settings}>
        <label className={styles.field}>
          Setup
          <select
            value={kind}
            onChange={(event) => {
              const setup = SETUPS.find(([k]) => k === event.target.value)?.[0];
              if (setup !== undefined) edit({ setup });
            }}
          >
            {SETUPS.map(([k, label]) => (
              <option key={k} value={k} disabled={k === 'orb' && !intraday}>
                {k === 'orb' && !intraday ? `${label} (intraday bars)` : label}
              </option>
            ))}
          </select>
        </label>
        {kind === 'orb' && (
          <NumberField
            label="Opening range (minutes)"
            text="Range"
            unit="min"
            kind="count"
            value={form.minutes}
            min={1}
            max={390}
            step={5}
            onCommit={(v) => {
              edit({ minutes: Math.round(v) });
            }}
          />
        )}
        {kind === 'level' && (
          <NumberField
            label="Level"
            kind="price"
            value={levelAt}
            above={0}
            max={1e15}
            step={0.01}
            onCommit={setLevel}
          />
        )}
        {kind === 'strategy' && (
          <label className={styles.field}>
            Strategy
            <select
              value={picked}
              onChange={(event) => {
                setStrategy(event.target.value);
              }}
            >
              {strategies.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        )}
        <NumberField
          label="Commission %"
          text="Commission"
          unit="%"
          value={form.cost_pct}
          min={0}
          max={5}
          step={0.01}
          onCommit={(v) => {
            edit({ cost_pct: v });
          }}
        />
        <NumberField
          label="Slippage (bps)"
          text="Slippage"
          unit="bps"
          value={form.slippage_bps}
          min={0}
          max={1000}
          step={1}
          onCommit={(v) => {
            edit({ slippage_bps: v });
          }}
        />
        <label className={styles.field}>
          Spread
          <select
            value={form.spread}
            onChange={(event) => {
              const spread = SPREADS.find(([k]) => k === event.target.value)?.[0];
              if (spread !== undefined) edit({ spread });
            }}
          >
            {SPREADS.map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <MyDefaultButtons form="setup_history" values={form} />
        <Button
          variant="primary"
          disabled={run.isPending || (kind === 'strategy' && strategies.length === 0)}
          onClick={() => {
            if (drawn !== undefined) run.mutate({ id: drawn.id, bar: lastBar, request });
          }}
        >
          Run
        </Button>
      </div>
      <p className={`${styles.note} ${styles.section}`}>
        Each new configuration you run on {symbolName(symbol)} counts: the interval widens with the
        number tried, so a setup found by trying many is not taken for an edge.
      </p>
      {/* A failed Run's error is of its own request; another drawing shows the empty state. */}
      {run.isError && !stale ? (
        <p className={styles.empty} role="alert">
          No history: {run.error?.message}
        </p>
      ) : run.isPending ? (
        <Skeleton label="Playing every past firing…" />
      ) : history === undefined ? (
        <p className={`${styles.summary} ${styles.section}`}>
          Choose a setup and its costs, then Run: every past firing is entered at the next bar’s
          open and played to this drawing’s target and stop ({format(h, 'count')} bars at most).
        </p>
      ) : (
        <Result history={history} stale={stale} />
      )}
    </div>
  );
}

function Result({ history, stale }: { history: SetupHistory; stale: boolean }) {
  const knobs = useSettingsStore((s) => s.setupHistory);
  const zone = useDisplayTimeZone();
  const g = history.all;
  const neither = g.n > 0 ? g.neither / g.n : 0;
  const both = g.target + g.stop > 0 ? g.both / (g.target + g.stop) : 0;
  return (
    <>
      {stale && (
        <p className={`${styles.note} ${styles.section}`} role="status">
          The drawing or the fields changed since this Run: Run again to see them.
        </p>
      )}
      <VerdictCard title="Setup history" verdict={setupHistoryVerdict(history, knobs)} />
      {neither > knobs.neither_warn && (
        <p className={`${styles.note} ${styles.section}`} role="note">
          {pct(neither)} of the firings hit neither level by the horizon: the target or the stop is
          far for {format(history.h, 'count')} bars, and their R is wherever the price was.
        </p>
      )}
      {history.spread_note !== null && (
        <p className={`${styles.note} ${styles.section}`}>
          Spread not charged: {history.spread_note}.
        </p>
      )}
      {history.side === 'short' && (
        <p className={`${styles.note} ${styles.section}`}>
          A short’s borrow is not charged: its fee and availability are not known here.
        </p>
      )}
      <section className={styles.section} aria-label="Samples">
        <h3 className={styles.heading}>
          The setup against a random bar ({format(history.target_sigmas, 'ratio')}σ target,{' '}
          {format(history.stop_sigmas, 'ratio')}σ stop)
        </h3>
        <table className={styles.table} aria-label="Setup history samples">
          <thead>
            <tr>
              <th scope="col">Sample</th>
              <th scope="col">Firings</th>
              <th scope="col">Hit</th>
              <th scope="col">Break-even</th>
              <th scope="col">R gross</th>
              <th scope="col">R net</th>
            </tr>
          </thead>
          <tbody>
            <Row name="All history" g={history.all} />
            <Row name={`Since ${formatBarTime(history.recent_from, zone)}`} g={history.recent} />
            <Row name="Random bar" g={history.baseline} />
            <Row name="Random bar, recent" g={history.baseline_recent} />
          </tbody>
        </table>
        {g.both > 0 && (
          <p className={styles.summary}>
            {format(g.both, 'count')} firings ({pct(both)}) touched both levels in one bar and count
            as the stop; the Brownian bridge splits them: hit {pct(g.bridge_hit)}, mean{' '}
            {r(g.bridge_mean_net)} net.
          </p>
        )}
      </section>
      <Fold id="setup_history">
        <section className={styles.section} aria-label="By regime">
          <h3 className={styles.heading}>By regime and volatility (mean R net, lift)</h3>
          <table className={styles.table} aria-label="Setup history by regime">
            <thead>
              <tr>
                <th scope="col">Regime</th>
                <th scope="col">Volatility below 50</th>
                <th scope="col">From 50</th>
              </tr>
            </thead>
            <tbody>
              {REGIMES.map(([regime, label]) => (
                <tr key={regime}>
                  <th scope="row">{label}</th>
                  {[false, true].map((high) => {
                    const c = history.cells.find((x) => x.regime === regime && x.high_vol === high);
                    const s = c?.summary ?? null;
                    return (
                      <td key={String(high)}>
                        {s === null
                          ? `${format(c?.n ?? 0, 'count')} (too few)`
                          : `${r(s.mean_net)} (${r(s.lift)}), ${format(s.n, 'count')}`}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section className={styles.section} aria-label="Excursions">
          <h3 className={styles.heading}>Adverse and favourable excursions (R)</h3>
          <table className={styles.table} aria-label="Setup history excursions">
            <thead>
              <tr>
                <th scope="col">Firings</th>
                {history.quantiles.map((q) => (
                  <th key={q} scope="col">
                    MAE {pct(q)}
                  </th>
                ))}
                <th scope="col">MFE median</th>
              </tr>
            </thead>
            <tbody>
              {history.excursions.map((e) => (
                <tr key={e.group}>
                  <th scope="row">{EXCURSION_GROUPS[e.group]}</th>
                  {history.quantiles.map((q, i) => (
                    <td key={q}>{r(e.mae[i])}</td>
                  ))}
                  <td>{r(e.mfe[1])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section className={styles.section} aria-label="Last firings">
          <h3 className={styles.heading}>The last firings</h3>
          <table className={styles.table} aria-label="Setup history firings">
            <thead>
              <tr>
                <th scope="col">Bar</th>
                <th scope="col">Exit</th>
                <th scope="col">R gross</th>
                <th scope="col">R net</th>
              </tr>
            </thead>
            <tbody>
              {history.firings.map((f) => (
                <tr key={String(f.time)}>
                  <td>{formatBarTime(f.time, zone)}</td>
                  <td>{OUTCOMES[f.outcome]}</td>
                  <td>{r(f.r_gross)}</td>
                  <td>{r(f.r_net)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </Fold>
      <p className={`${styles.note} ${styles.section}`}>
        {format(history.skipped, 'count')} firings could not enter (too early for the volatility, or
        too late in the session){history.open > 0 ? '; one is still running' : ''}. Survivorship:{' '}
        {symbolName(history.symbol)} is in the list because it is here today, so its past may look
        better than that of the stocks that were dropped (
        <LearnLink target="setup-history">how it is measured</LearnLink>). A research tool, not
        investment advice.
      </p>
    </>
  );
}
