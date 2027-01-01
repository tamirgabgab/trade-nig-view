import { useRef, useState } from 'react';

import {
  useAccountActions,
  useAccountView,
  usePortfolioModels,
  type Account,
  type Control,
} from '../api/accounts.ts';
import { useReconciliationLabel } from '../api/agents.ts';
import { isIntraday } from '../api/bars.ts';
import { drawnBand, useEvaluation, useEvaluationLabel } from '../api/evaluation.ts';
import { errorText } from '../api/client.ts';
import { useSymbols } from '../api/market.ts';
import { useProfiles } from '../api/strategies.ts';
import { CsvButton } from '../components/CsvButton.tsx';
import { CUTS_RISK_NOTE, cutsRisk } from '../components/modelRole.ts';
import { PassportTable } from '../components/PassportTable.tsx';
import { ReasonDialog } from '../components/ReasonDialog.tsx';
import { passportText } from '../components/passportText.ts';
import { csvFileName } from '../components/csv.ts';
import { accountJournal, accountTrades, zonesOf } from '../components/csvTables.ts';
import { EquityChart } from '../components/EquityChart.tsx';
import { formatDay } from '../components/calendar.ts';
import { formatBarTime } from '../components/formatClock.ts';
import { direction, format, inColor } from '../components/formatNumber.ts';
import { SymbolButton } from '../components/SymbolButton.tsx';
import { symbolName } from '../components/symbolName.ts';
import { tabPanel } from '../components/tabPanel.ts';
import { Tabs } from '../components/Tabs.tsx';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { useRowFocus } from '../components/useRowFocus.ts';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { EvaluationTab } from './EvaluationTab.tsx';
import { FormulaBadge, FormulaChanges } from './FormulaChanges.tsx';
import { ReconciliationTab } from './ReconciliationTab.tsx';
import { RiskCard } from './RiskCard.tsx';
import { StopRuleLine } from './StopRuleLine.tsx';
import { TrendAssets } from './TrendAssets.tsx';
import { AccountFactors } from '../components/AccountFactors.tsx';
import {
  barDay,
  ORDER_KINDS,
  price,
  rowAction,
  shekels,
  signedPercent,
  unitsNumber,
} from './ticketText.ts';
import { Button } from '../components/Button.tsx';
import { Badge } from '../components/Badge.tsx';
import { Kpi } from '../components/Kpi.tsx';

const TABS = [
  ['positions', 'Positions'],
  ['orders', 'Orders waiting'],
  ['trades', 'Closed trades'],
  ['journal', 'Journal'],
  ['reconciliation', 'Reconciliation'],
  ['evaluation', 'Track record'],
] as const;
type Tab = (typeof TABS)[number][0];
/** A trend portfolio's (BT4): its assets are parts of one account, not trades with a signal. */
const TREND_TABS: readonly Tab[] = ['positions', 'journal', 'evaluation'];

/** What a trend portfolio's row lacked when its account opened, told beside it for good. */
const trendNotes = ({ passes, holdout, robust, role }: NonNullable<Account['trend']>): string =>
  [
    passes && holdout !== false && role === 'risk' && CUTS_RISK_NOTE,
    !passes && `Out of sample its row did not ${role === 'risk' ? 'cut risk' : 'beat holding'}.`,
    holdout === false &&
      `On the holdout its row did not ${role === 'risk' ? 'cut risk' : 'beat holding'}.`,
    robust === null
      ? 'Its robustness was not checked before it opened.'
      : robust
        ? 'Its row passed every robustness test that ran.'
        : 'Its row failed a robustness test before it opened.',
  ]
    .filter(Boolean)
    .join(' ');

const STATUS = { live: 'Live', paused: 'Paused', stopped: 'Stopped', retired: 'Retired' } as const;
const WEIGHTS = {
  equal: 'equal weights',
  fixed: 'fixed weights',
  risk_parity: 'risk parity',
  erc: 'equal risk contribution',
  hrp: 'hierarchical risk parity',
  capped: 'capped minimum variance',
};

/**
 * A live account (AG2, ADR 0090): its shekels, the profit in two parts (the trading and the
 * dollar), its curve against buy-and-hold, positions marked during a session (provisional),
 * orders, closed trades and journal (late decisions marked), its reconciliation against the final
 * data (AG3), its limits now (AG4), its evaluation against its models' band (AG5), its stop rule
 * (BT4); Pause, Resume, Retire and Reset, the last two with the user's reason. The kill switch
 * stops it for good (AG4): Retire and Reset only. A trend portfolio (BT4) shows its assets and
 * what its next rebalance trades instead of positions, orders and trades.
 */
export function AccountDetail({
  account,
  onRetired,
}: {
  account: Account;
  /** Retired (``reset``: for a new start, the start panel opens). */
  onRetired: (reset: boolean) => void;
}) {
  const zone = useDisplayTimeZone();
  const actions = useAccountActions();
  const view = useAccountView(account.id);
  const passports = usePortfolioModels().filter((m) => account.models.includes(m.name));
  const [tab, setTab] = useState<Tab>('positions');
  // A paper account's marker on the chart (LP2): the Journal tab, on its row.
  const box = useRef<HTMLTableSectionElement>(null);
  const focus = useRowFocus(
    (go) => (go.place === 'account' && go.id === account.id ? go.row : null),
    {
      box,
      onTake: () => {
        setTab('journal');
      },
    },
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<'retire' | 'reset' | null>(null);
  const bars = useProfiles().data?.find((p) => p.id === account.profile)?.decisionIntervals[0];
  const intraday = bars === undefined || isIntraday(bars);
  const when = (t: string | number) => formatBarTime(barDay(t, intraday), zone);
  const v = view.data;
  const symbols = useSymbols().data;
  const late = new Set(v?.late ?? []);
  const reconciliation = useReconciliationLabel(account.id, account.trend === null);
  const evaluation = useEvaluationLabel(account.id, account.cursor != null);
  // Its band on the chart (AG5), once its models' records are in: the same points as its curve.
  const band = useEvaluation(account.id, null, account.cursor != null).data?.band;

  const trend = account.trend;
  const act = (request: Promise<unknown>) => {
    setBusy(true);
    setError(null);
    request.then(
      () => {
        setBusy(false);
      },
      (e: unknown) => {
        setBusy(false);
        setError(errorText(e));
      },
    );
  };
  const control = (kind: Control) => {
    act(actions.control(account.id, kind));
  };
  // Flat until its first run: its shekels at the start.
  const equity = v?.live_equity ?? account.equity ?? account.capital;
  const percent = (value: number | null | undefined) =>
    value == null ? '—' : signedPercent((100 * value) / account.capital);

  return (
    <section className={styles.detail} aria-labelledby="account-title">
      <header className={styles.ticketHead}>
        <h2 id="account-title" className={styles.ticketTitle}>
          {account.name}
        </h2>
        <Badge>{STATUS[account.status]}</Badge>
        <FormulaBadge account={account} />
        <span className={styles.muted}>
          {account.models.join(' + ')}
          {account.portfolio && trend === null && ` (${WEIGHTS[account.weighting]})`} · from{' '}
          {formatDay(account.start)} · {shekels(account.capital)} at{' '}
          <span data-digits>{format(account.rate0, 'fx')}</span> ₪/$ ·{' '}
          {account.symbols.map(symbolName).join(', ')}
        </span>
      </header>
      {account.models.some(cutsRisk) && <p className={research.note}>{CUTS_RISK_NOTE}</p>}
      {trend !== null && <p className={research.note}>{trendNotes(trend)}</p>}
      {passports.map((m) => (
        <details key={m.name}>
          <summary>
            {m.name}. {passportText(m.passport)}
          </summary>
          {m.passport && <PassportTable passport={m.passport} name={m.name} />}
        </details>
      ))}
      {account.status !== 'retired' && (
        <div className={styles.actions}>
          {account.status === 'stopped' ? null : account.status === 'live' ? (
            <Button
              disabled={busy}
              title="No new entry from now; the exits go on"
              onClick={() => {
                control('pause');
              }}
            >
              Pause
            </Button>
          ) : (
            <Button
              disabled={busy}
              title={
                trend === null
                  ? 'Entries again from the next close'
                  : 'Buys again from its next rebalance'
              }
              onClick={() => {
                control('resume');
              }}
            >
              Resume
            </Button>
          )}
          <Button
            variant="danger"
            className={styles.end}
            disabled={busy}
            onClick={() => {
              setConfirming('retire');
            }}
          >
            Retire
          </Button>
          {trend === null && (
            <Button
              disabled={busy}
              onClick={() => {
                setConfirming('reset');
              }}
            >
              Reset
            </Button>
          )}
        </div>
      )}
      {account.status !== 'retired' && (account.status !== 'stopped' || account.stop_rule) && (
        <StopRuleLine
          account={account}
          busy={busy}
          onAdd={() => {
            act(actions.addRule(account.id));
          }}
        />
      )}
      {account.paused_by_rule && (
        <p className={styles.caution} role="note">
          Its stop rule paused it: its record is below its expected band. What it had decided at
          that close still fills at the next open; since then it only sells. Resume it or retire it.
        </p>
      )}
      <FormulaChanges account={account} />
      {account.retired_why !== null && (
        <p className={research.note}>Retired: {account.retired_why}</p>
      )}
      {error !== null && (
        <p className={research.error} role="alert">
          {error}
        </p>
      )}
      {view.isError && (
        <p className={research.error} role="alert">
          {errorText(view.error)}
        </p>
      )}
      {account.status === 'stopped' && (
        <p className={research.note}>
          The kill switch stopped it
          {v?.risk?.killed != null ? ` at ${when(v.risk.killed)}` : ''}: it sold everything and
          enters nothing more. Reset starts a new account.
        </p>
      )}
      {account.cursor == null && (
        <p className={research.note}>
          Flat until its first session ({formatDay(account.start)}) closes a bar:{' '}
          {trend === null
            ? 'its first entry is a new signal of the model.'
            : 'it buys its shares at that session’s open.'}
        </p>
      )}
      <dl className={styles.kpis}>
        <Kpi boxed label="Equity" value={shekels(equity, false, account.rate)} />
        <Kpi
          boxed
          label="Since start"
          tone={account.profit}
          value={account.profit != null ? shekels(account.profit, true, account.rate) : '—'}
          sub={account.profit != null ? percent(account.profit) : undefined}
        />
        <Kpi
          boxed
          label="Today"
          tone={v?.today}
          value={v?.today != null ? shekels(v.today, true, account.rate) : '—'}
        />
        <Kpi
          boxed
          label="Trading"
          value={account.trading != null ? shekels(account.trading, true, account.rate) : '—'}
          title="What the trading made, at today’s rate: (E_t − E_0)·X_t"
        />
        <Kpi
          boxed
          label="The dollar"
          value={account.dollar != null ? shekels(account.dollar, true, account.rate) : '—'}
          title="What the dollar’s move made on the amount converted at the start: E_0·(X_t − X_0)"
        />
        <Kpi
          boxed
          label="₪ per $"
          value={<span data-digits>{format(account.rate, 'fx')}</span>}
          title={
            account.rate_day != null
              ? `The Bank of Israel’s rate of ${formatDay(account.rate_day)} (at the start: ${format(account.rate0, 'fx')} of ${formatDay(account.rate0_day)})`
              : 'No rate yet'
          }
        />
      </dl>
      {v !== undefined && v.time.length > 0 && (
        <>
          <p className={styles.muted}>
            As of {when(v.time.at(-1) ?? 0)}
            {v.provisional
              ? ': a session is open, the positions marked at its newest price (provisional until the bar closes and the final data arrives).'
              : '.'}
          </p>
          <EquityChart
            time={v.time.map((t) => barDay(t, intraday))}
            equity={v.curve}
            held={v.held}
            split={null}
            capital={account.capital}
            height={200}
            zone={zone}
            label={account.name}
            band={drawnBand(band)}
          />
        </>
      )}
      {v?.risk != null && <RiskCard risk={v.risk} when={when} />}
      {account.cursor != null && <AccountFactors account={account.id} />}
      <Tabs
        id="account"
        label="Account"
        tabs={TABS.filter(([id]) => trend === null || TREND_TABS.includes(id)).map(([id, name]) => [
          id,
          id === 'reconciliation'
            ? reconciliation
            : id === 'evaluation'
              ? evaluation
              : id === 'positions' && trend !== null
                ? 'Assets'
                : name,
        ])}
        value={tab}
        onChange={setTab}
      />
      <div {...tabPanel('account', tab)} className={styles.tabPanel}>
        {v &&
          ((tab === 'trades' && v.trades.length > 0) ||
            (tab === 'journal' && v.journal.length > 0)) && (
            <CsvButton
              size="sm"
              name={tab === 'trades' ? 'paper trades' : 'agent journal'}
              table={() =>
                tab === 'trades'
                  ? accountTrades(v, zonesOf(symbols))
                  : accountJournal(v, zonesOf(symbols))
              }
              file={() => csvFileName(['paper', account.name, tab])}
            />
          )}
        {tab === 'positions' && v?.now != null && <TrendAssets now={v.now} />}
        {tab === 'positions' &&
          v?.now == null &&
          (v && v.positions.length > 0 ? (
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col">Symbol</th>
                  <th scope="col">Side</th>
                  <th scope="col">Units</th>
                  <th scope="col">Since</th>
                  <th scope="col">Entry</th>
                  <th scope="col">Price</th>
                  <th scope="col">Profit</th>
                </tr>
              </thead>
              <tbody>
                {v.positions.map((p) => (
                  <tr key={`${p.strategy} ${p.symbol}`}>
                    <th scope="row">
                      <SymbolButton symbol={p.symbol} />
                    </th>
                    <td>{p.side}</td>
                    <td>{unitsNumber(p.units)}</td>
                    <td>{when(p.entry_time)}</td>
                    <td>{price(p.entry_price)}</td>
                    <td>{p.mark != null ? `${price(p.mark)} (provisional)` : price(p.price)}</td>
                    <td data-dir={direction(p.profit)}>{inColor(shekels(p.profit, true))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            v !== undefined && (
              <p className={research.note}>
                {trend === null
                  ? 'No position open.'
                  : account.status === 'retired'
                    ? 'Nothing held: it was sold when it was retired.'
                    : 'Nothing held yet. Its row on the Leaderboard’s Portfolio shows its shares at the newest close.'}
              </p>
            )
          ))}
        {tab === 'orders' &&
          (v && v.pending.length > 0 ? (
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
                {v.pending.map((o) => (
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
                    <td>
                      {o.filled != null
                        ? `filled at ${price(o.filled)} (provisional)`
                        : o.price != null
                          ? price(o.price)
                          : 'next open'}
                    </td>
                    <td>{when(o.decided_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className={research.note}>No order waiting.</p>
          ))}
        {tab === 'trades' &&
          (v && v.trades.some((t) => !t.open) ? (
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col">Symbol</th>
                  <th scope="col">Side</th>
                  <th scope="col">Entry</th>
                  <th scope="col">Exit</th>
                  <th scope="col">Return</th>
                  <th scope="col">Reason</th>
                </tr>
              </thead>
              <tbody>
                {v.trades
                  .filter((t) => !t.open)
                  .reverse()
                  .map((t) => (
                    <tr key={`${t.strategy} ${t.symbol} ${String(t.entry_time)}`}>
                      <th scope="row">
                        <SymbolButton symbol={t.symbol} />
                      </th>
                      <td>{t.side}</td>
                      <td>
                        {when(t.entry_time)} at {price(t.entry_price)}
                      </td>
                      <td>
                        {when(t.exit_time)} at {price(t.exit_price)}
                      </td>
                      <td data-dir={direction(t.ret)}>{inColor(signedPercent(100 * t.ret))}</td>
                      <td>{t.reason}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          ) : (
            <p className={research.note}>No trade closed yet.</p>
          ))}
        {tab === 'journal' && (
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">#</th>
                <th scope="col">Bar</th>
                <th scope="col">Kind</th>
                <th scope="col">Symbol</th>
                <th scope="col" title="Its strategy, a setup tag (LP3): read only">
                  Setup
                </th>
                <th scope="col">Action</th>
                <th scope="col">Units</th>
                <th scope="col">Price</th>
                <th scope="col">Written</th>
              </tr>
            </thead>
            <tbody ref={box}>
              {[...(v?.journal ?? [])].reverse().map((row) => (
                <tr
                  key={row.seq}
                  aria-current={row.seq === focus || undefined}
                  data-focused={row.seq === focus || undefined}
                >
                  <th scope="row">{row.seq}</th>
                  <td>{row.bar_time != null ? when(row.bar_time) : ''}</td>
                  <td>
                    {row.kind}
                    {late.has(row.seq) && (
                      <>
                        {' '}
                        <Badge
                          tone="warning"
                          title="Written after the open it was for: ChartLab was closed, or its past was decided again"
                        >
                          late
                        </Badge>
                      </>
                    )}
                  </td>
                  <td>{row.symbol ? symbolName(row.symbol) : ''}</td>
                  <td>{row.strategy ? <Badge>{row.strategy}</Badge> : ''}</td>
                  <td>{rowAction(row)}</td>
                  <td>{row.units != null && row.units !== 0 ? unitsNumber(row.units) : ''}</td>
                  <td>{row.price != null ? price(row.price) : ''}</td>
                  <td>{row.wall ? formatBarTime(Date.parse(row.wall) / 1000, zone) : ''}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {tab === 'reconciliation' && <ReconciliationTab id={account.id} when={when} account />}
        {tab === 'evaluation' &&
          (account.cursor != null ? (
            <EvaluationTab id={account.id} trend={trend !== null} />
          ) : (
            <p className={research.note}>Its track record starts with its first run.</p>
          ))}
      </div>
      <p className={styles.disclaimer}>
        Paper only: no order leaves ChartLab. A model’s record, not financial advice.
      </p>
      {confirming !== null && (
        <ReasonDialog
          title={confirming === 'retire' ? 'Retire the account' : 'Reset the account'}
          message={
            confirming === 'retire'
              ? `Retire “${account.name}”? It is sold at this moment and stops for good; it stays in the history.`
              : `Reset “${account.name}”? It is retired (it stays in the history) and a new account of the profile starts.`
          }
          confirmLabel={confirming === 'retire' ? 'Retire the account' : 'Retire and start anew'}
          onSubmit={(reason) =>
            actions.retire(account.id, reason).then(() => {
              onRetired(confirming === 'reset');
            })
          }
          onClose={() => {
            setConfirming(null);
          }}
        />
      )}
    </section>
  );
}
