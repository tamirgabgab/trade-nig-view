import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import {
  deleteAgent,
  runAgent,
  useAgentJournal,
  useAgentView,
  useReconciliationLabel,
  type Agent,
} from '../api/agents.ts';
import { DEFAULT_COSTS } from '../api/backtest.ts';
import { isInterval, isIntraday } from '../api/bars.ts';
import { drawnBand, useEvaluation, useEvaluationLabel } from '../api/evaluation.ts';
import { useProfiles } from '../api/strategies.ts';
import { errorText } from '../api/client.ts';
import { ConfirmDialog } from '../components/ConfirmDialog.tsx';
import { formatDay } from '../components/calendar.ts';
import { EquityChart } from '../components/EquityChart.tsx';
import { formatBarTime } from '../components/formatClock.ts';
import { SymbolButton } from '../components/SymbolButton.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import research from '../research/Research.module.css';
import { tabPanel } from '../components/tabPanel.ts';
import { Tabs } from '../components/Tabs.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Agents.module.css';
import { EvaluationTab } from './EvaluationTab.tsx';
import { ReconciliationTab } from './ReconciliationTab.tsx';
import { RiskCard } from './RiskCard.tsx';
import { SampleMarks } from './SampleMarks.tsx';
import {
  barDay,
  money,
  ORDER_KINDS,
  price,
  rowAction,
  signedPercent,
  unitsNumber,
} from './ticketText.ts';
import { Button } from '../components/Button.tsx';
import { Kpi } from '../components/Kpi.tsx';
import { direction, inColor } from '../components/formatNumber.ts';

const TABS = [
  ['positions', 'Positions'],
  ['orders', 'Orders waiting'],
  ['journal', 'Journal'],
  ['reconciliation', 'Reconciliation'],
  ['evaluation', 'Track record'],
] as const;
type Tab = (typeof TABS)[number][0];

/**
 * One agent: its KPIs, equity, its limits now (AG4), positions, orders and journal (a forward
 * one's reconciliation and evaluation against its models' band too), run, delete, trades on the
 * chart.
 */
export function AgentDetail({ agent, onDeleted }: { agent: Agent; onDeleted: () => void }) {
  const zone = useDisplayTimeZone();
  const client = useQueryClient();
  const view = useAgentView(agent);
  const journal = useAgentJournal(agent);
  const [tab, setTab] = useState<Tab>('positions');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const symbols = agent.definition.strategies.flatMap((s) => s.symbols);
  const [symbol, setSymbol] = useState(symbols[0] ?? '');
  const d = agent.definition;
  const capital = d.settings?.capital ?? DEFAULT_COSTS.capital;
  const r = view.data;
  const rows = journal.data ?? [];
  const expired = rows.filter((row) => row.kind === 'order' && row.action === 'expire').length;
  // Its profile's decision bars: a day's bar is shown as its day.
  const bars = useProfiles().data?.find((p) => p.id === d.profile)?.decisionIntervals[0];
  const intraday = bars === undefined || isIntraday(bars);
  const when = (t: string | number) => formatBarTime(barDay(t, intraday), zone);
  const started = agent.hash != null;
  // A replay reads final bars only: nothing to reconcile.
  const forward = started && d.mode === 'forward';
  const reconciliation = useReconciliationLabel(agent.id, forward);
  const evaluation = useEvaluationLabel(agent.id, forward);
  const band = useEvaluation(agent.id, null, forward).data?.band;
  // A replay has no forward record: its band is its backtest (AG5).
  const tabs = TABS.filter(([id]) => forward || (id !== 'reconciliation' && id !== 'evaluation'));

  const run = () => {
    setBusy(true);
    setError(null);
    runAgent(agent.id).then(
      () => {
        setBusy(false);
        void client.invalidateQueries({ queryKey: ['agents'] });
        void client.invalidateQueries({ queryKey: ['agent-run'] });
        void client.invalidateQueries({ queryKey: ['agent-journal', agent.id] });
      },
      (e: unknown) => {
        setBusy(false);
        setError(errorText(e));
      },
    );
  };
  const remove = () => {
    setConfirming(false);
    deleteAgent(agent).then(
      () => {
        void client.invalidateQueries({ queryKey: ['agents'] });
        onDeleted();
      },
      (e: unknown) => {
        setError(errorText(e));
      },
    );
  };
  // The symbol's trades on one interval: the chart shows one.
  const mine = (r?.trades ?? []).filter((t) => t.symbol === symbol);
  const trades = mine.filter((t) => t.interval === mine[0]?.interval);
  const showTrades = () => {
    const interval = trades[0]?.interval;
    if (interval === undefined || !isInterval(interval)) return;
    useStrategyStore.getState().setAgentTrades({ symbol, interval, trades });
    useChartStore.getState().setSymbol(symbol);
    useChartStore.getState().setInterval(interval);
    useUiStore.getState().setView('chart');
  };
  const last = r?.equity.at(-1);
  const held = r?.buy_and_hold_equity.at(-1);

  return (
    <section className={styles.detail} aria-labelledby="agent-title">
      <header className={styles.ticketHead}>
        <h2 id="agent-title" className={styles.ticketTitle}>
          {agent.name}
        </h2>
        <span className={styles.muted}>
          {d.mode === 'replay'
            ? `Replay ${formatDay(d.start)} to ${d.end != null ? formatDay(d.end) : '—'}`
            : `Forward from ${formatDay(d.start)}`}{' '}
          · {d.strategies.map((s) => s.strategy).join(', ')} · {money(capital)}
        </span>
        <SampleMarks samples={r?.samples ?? []} frozen={agent.frozen} />
      </header>
      <div className={styles.actions}>
        <Button variant="primary" disabled={busy} onClick={run}>
          {busy ? 'Running…' : 'Run to the last closed bar'}
        </Button>
        <label className={research.field}>
          Symbol
          <select
            value={symbol}
            onChange={(e) => {
              setSymbol(e.target.value);
            }}
          >
            {symbols.map((s) => (
              <option key={s} value={s}>
                {symbolName(s)}
              </option>
            ))}
          </select>
        </label>
        <Button disabled={trades.length === 0} onClick={showTrades}>
          Show trades on the chart
        </Button>
        <Button
          variant="danger"
          className={styles.end}
          onClick={() => {
            setConfirming(true);
          }}
        >
          Delete
        </Button>
      </div>
      {error !== null && (
        <p className={research.error} role="alert">
          {error}
        </p>
      )}
      {!started && (
        <p className={research.note}>
          Not started yet: run it to freeze its model and start its journal.
        </p>
      )}
      {view.isError && (
        <p className={research.error} role="alert">
          {errorText(view.error)}
        </p>
      )}
      {r !== undefined && last !== undefined && (
        <>
          <dl className={styles.kpis}>
            <Kpi boxed label="Equity" value={money(last)} />
            <Kpi
              boxed
              label="Since start"
              tone={last - capital}
              value={signedPercent(100 * (last / capital - 1))}
            />
            <Kpi
              boxed
              label="Buy-and-hold"
              tone={held !== undefined ? held - capital : null}
              value={held !== undefined ? signedPercent(100 * (held / capital - 1)) : '—'}
            />
            <Kpi boxed label="Open positions" value={String(r.positions.length)} />
            <Kpi boxed label="Orders waiting" value={String(r.pending.length)} />
            <Kpi boxed label="Expired unfilled" value={String(expired)} />
          </dl>
          <p className={styles.muted}>
            As of {when(r.time.at(-1) ?? r.cursor)}: equity sold at the last closes.
          </p>
          <EquityChart
            time={r.time.map((t) => barDay(t, intraday))}
            equity={r.equity}
            held={r.buy_and_hold_equity}
            split={null}
            capital={capital}
            height={200}
            zone={zone}
            label={agent.name}
            band={forward ? drawnBand(band) : null}
          />
          {r.risk != null && <RiskCard risk={r.risk} when={when} />}
        </>
      )}
      {started && (
        <>
          <Tabs
            id="agent"
            label="Agent"
            tabs={tabs.map(([id, name]) => [
              id,
              id === 'reconciliation' ? reconciliation : id === 'evaluation' ? evaluation : name,
            ])}
            value={tab}
            onChange={setTab}
          />
          <div {...tabPanel('agent', tab)} className={styles.tabPanel}>
            {tab === 'positions' &&
              (r && r.positions.length > 0 ? (
                <table className={styles.table}>
                  <thead>
                    <tr>
                      <th scope="col">Symbol</th>
                      <th scope="col">Side</th>
                      <th scope="col">Units</th>
                      <th scope="col">Since</th>
                      <th scope="col">Entry</th>
                      <th scope="col">Last</th>
                      <th scope="col">Change</th>
                    </tr>
                  </thead>
                  <tbody>
                    {r.positions.map((p) => (
                      <tr key={`${p.strategy} ${p.symbol}`}>
                        <th scope="row">
                          <SymbolButton symbol={p.symbol} />
                        </th>
                        <td>{p.side}</td>
                        <td>{unitsNumber(p.units)}</td>
                        <td>{when(p.entry_time)}</td>
                        <td>{price(p.entry_price)}</td>
                        <td>{price(p.price)}</td>
                        <td
                          data-dir={direction(
                            (p.side === 'long' ? 1 : -1) * (p.price - p.entry_price),
                          )}
                        >
                          {inColor(
                            signedPercent(
                              100 * (p.side === 'long' ? 1 : -1) * (p.price / p.entry_price - 1),
                            ),
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className={research.note}>No position open.</p>
              ))}
            {tab === 'orders' &&
              (r && r.pending.length > 0 ? (
                <table className={styles.table}>
                  <thead>
                    <tr>
                      <th scope="col">Symbol</th>
                      <th scope="col">Order</th>
                      <th scope="col">Type</th>
                      <th scope="col">Price</th>
                      <th scope="col">Made at</th>
                    </tr>
                  </thead>
                  <tbody>
                    {r.pending.map((o) => (
                      <tr key={`${o.strategy} ${o.symbol}`}>
                        <th scope="row">
                          <SymbolButton symbol={o.symbol} />
                        </th>
                        <td>
                          {o.action === 'close'
                            ? 'close'
                            : `${o.action} ${o.side === 1 ? 'long' : 'short'}`}
                        </td>
                        <td>{ORDER_KINDS[o.order]}</td>
                        <td>{o.price != null ? price(o.price) : 'next open'}</td>
                        <td>{when(o.decided_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className={research.note}>No order waiting.</p>
              ))}
            {tab === 'journal' && (
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th scope="col">#</th>
                    <th scope="col">Bar</th>
                    <th scope="col">Kind</th>
                    <th scope="col">Symbol</th>
                    <th scope="col">Action</th>
                    <th scope="col">Units</th>
                    <th scope="col">Price</th>
                  </tr>
                </thead>
                <tbody>
                  {[...rows].reverse().map((row) => (
                    <tr key={row.seq}>
                      <th scope="row">{row.seq}</th>
                      <td>{row.bar_time != null ? when(row.bar_time) : ''}</td>
                      <td>{row.kind}</td>
                      <td>{row.symbol ? symbolName(row.symbol) : ''}</td>
                      <td>{rowAction(row)}</td>
                      <td>{row.units != null && row.units !== 0 ? unitsNumber(row.units) : ''}</td>
                      <td>{row.price != null ? price(row.price) : ''}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {tab === 'reconciliation' && <ReconciliationTab id={agent.id} when={when} />}
            {tab === 'evaluation' && <EvaluationTab id={agent.id} />}
          </div>
        </>
      )}
      <p className={styles.disclaimer}>Paper only: no order leaves ChartLab.</p>
      {confirming && (
        <ConfirmDialog
          title="Delete the agent"
          message={`Delete the paper agent “${agent.name}” and its journal? This cannot be undone.`}
          confirmLabel={`Delete ${agent.name}`}
          onConfirm={remove}
          onCancel={() => {
            setConfirming(false);
          }}
        />
      )}
    </section>
  );
}
