import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';

import {
  deleteAgent,
  runAgent,
  useAgentJournal,
  useAgents,
  useAgentView,
  type Agent,
} from '../api/agents.ts';
import { isInterval, isIntraday } from '../api/bars.ts';
import { useProfiles } from '../api/strategies.ts';
import { errorText } from '../api/client.ts';
import { ConfirmDialog } from '../components/ConfirmDialog.tsx';
import { EquityChart } from '../components/EquityChart.tsx';
import { formatBarTime } from '../components/formatClock.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import research from '../research/Research.module.css';
import settingsCss from '../components/SettingsDialog.module.css';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Agents.module.css';
import { NewAgentPanel } from './NewAgentPanel.tsx';
import { barDay, money, ORDER_KINDS, price, signedPercent, unitsText } from './ticketText.ts';

const TABS = [
  ['positions', 'Positions'],
  ['orders', 'Orders waiting'],
  ['journal', 'Journal'],
] as const;
type Tab = (typeof TABS)[number][0];

/** The capital an agent starts with (its settings', else the default). */
const capitalOf = (agent: Agent) => agent.definition.settings?.capital ?? 100_000;

function Kpi({ term, value }: { term: string; value: string }) {
  return (
    <div className={styles.kpi}>
      <dt>{term}</dt>
      <dd>{value}</dd>
    </div>
  );
}

/** One agent: its KPIs, equity, positions, orders and journal, run, delete, trades on the chart. */
function AgentDetail({ agent, onDeleted }: { agent: Agent; onDeleted: () => void }) {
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
  const capital = capitalOf(agent);
  const r = view.data;
  const rows = journal.data ?? [];
  const expired = rows.filter((row) => row.kind === 'order' && row.action === 'expire').length;
  // Its profile's decision bars: a day's bar is shown as its day.
  const bars = useProfiles().data?.find((p) => p.id === d.profile)?.decisionIntervals[0];
  const intraday = bars === undefined || isIntraday(bars);
  const when = (t: string | number) => formatBarTime(barDay(t, intraday), zone);
  const started = agent.hash != null;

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
  const trades = (r?.trades ?? []).filter((t) => t.symbol === symbol);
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
          {d.mode === 'replay' ? `Replay ${d.start} to ${d.end ?? '—'}` : `Forward from ${d.start}`}{' '}
          · {d.strategies.map((s) => s.strategy).join(', ')} · {money(capital)}
        </span>
      </header>
      <div className={styles.actions}>
        <button type="button" className={styles.primary} disabled={busy} onClick={run}>
          {busy ? 'Running…' : 'Run to the last closed bar'}
        </button>
        <label className={research.field}>
          Symbol
          <select
            className={research.choice}
            value={symbol}
            onChange={(e) => {
              setSymbol(e.target.value);
            }}
          >
            {symbols.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className={styles.button}
          disabled={trades.length === 0}
          onClick={showTrades}
        >
          Show trades on the chart
        </button>
        <button
          type="button"
          className={styles.danger}
          onClick={() => {
            setConfirming(true);
          }}
        >
          Delete
        </button>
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
            <Kpi term="Equity" value={money(last)} />
            <Kpi term="Since start" value={signedPercent(100 * (last / capital - 1))} />
            <Kpi
              term="Buy-and-hold"
              value={held !== undefined ? signedPercent(100 * (held / capital - 1)) : '—'}
            />
            <Kpi term="Open positions" value={String(r.positions.length)} />
            <Kpi term="Orders waiting" value={String(r.pending.length)} />
            <Kpi term="Expired unfilled" value={String(expired)} />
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
          />
        </>
      )}
      {started && (
        <>
          <div className={settingsCss.tabs} role="tablist" aria-label="Agent">
            {TABS.map(([id, name]) => (
              <button
                key={id}
                type="button"
                role="tab"
                id={`agent-tab-${id}`}
                aria-selected={tab === id}
                className={settingsCss.tab}
                onClick={() => {
                  setTab(id);
                }}
              >
                {name}
              </button>
            ))}
          </div>
          <div role="tabpanel" aria-labelledby={`agent-tab-${tab}`} className={styles.tabPanel}>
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
                        <th scope="row">{p.symbol}</th>
                        <td>{p.side}</td>
                        <td>{unitsText(p.units)}</td>
                        <td>{when(p.entry_time)}</td>
                        <td>{price(p.entry_price)}</td>
                        <td>{price(p.price)}</td>
                        <td>
                          {signedPercent(
                            100 * (p.side === 'long' ? 1 : -1) * (p.price / p.entry_price - 1),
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
                        <th scope="row">{o.symbol}</th>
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
                      <td>{row.symbol ?? ''}</td>
                      <td>{row.action ?? ''}</td>
                      <td>{row.units != null && row.units !== 0 ? unitsText(row.units) : ''}</td>
                      <td>{row.price != null ? price(row.price) : ''}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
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

/** The Paper agents tab (AG1b; mock 3A): the agents on the left, the chosen one on the right. */
export function PaperAgents() {
  const agents = useAgents();
  const list = agents.data ?? [];
  const [picked, setPicked] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  const agent = list.find((a) => a.id === picked) ?? list[0] ?? null;
  const close = () => {
    setCreating(false);
    opener.current?.focus();
  };
  return (
    <div className={styles.agents}>
      <nav className={styles.agentList} aria-label="Paper agents">
        <button
          ref={opener}
          type="button"
          className={styles.primary}
          aria-expanded={creating}
          onClick={() => {
            setCreating(true);
          }}
        >
          New paper agent
        </button>
        {agents.isError && (
          <p className={research.error} role="alert">
            {errorText(agents.error)}
          </p>
        )}
        {agents.isSuccess && list.length === 0 && (
          <p className={research.note}>
            No paper agent yet. Create one from a saved model: it trades on paper only.
          </p>
        )}
        <ul className={styles.tickets}>
          {list.map((a) => (
            <li key={a.id}>
              <button
                type="button"
                className={styles.item}
                aria-current={a.id === agent?.id ? 'true' : undefined}
                onClick={() => {
                  setPicked(a.id);
                }}
              >
                <strong>{a.name}</strong>
                <span className={styles.muted}>
                  {a.definition.mode} · {a.hash != null ? 'started' : 'not started'}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </nav>
      <div className={research.page}>
        {agent !== null && (
          <AgentDetail
            key={agent.id}
            agent={agent}
            onDeleted={() => {
              setPicked(null);
            }}
          />
        )}
      </div>
      {creating && (
        <NewAgentPanel
          onClose={close}
          onCreated={(created) => {
            void agents.refetch();
            setPicked(created.id);
            close();
          }}
        />
      )}
    </div>
  );
}
