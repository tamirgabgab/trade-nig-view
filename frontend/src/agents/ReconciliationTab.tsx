import { useState } from 'react';

import {
  useReconcile,
  useReconciliation,
  type Difference,
  type JournalRow,
  type Reconciliation,
} from '../api/agents.ts';
import { errorText } from '../api/client.ts';
import { useProfiles } from '../api/strategies.ts';
import { formatBarTime } from '../components/formatClock.ts';
import { format } from '../components/formatNumber.ts';
import { symbolName } from '../components/symbolName.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { price, unitsNumber, unitsText } from './ticketText.ts';
import { Button } from '../components/Button.tsx';
import { EventTime } from '../components/EventTime.tsx';

const WHAT: Record<Difference['what'], string> = {
  changed: 'Changed',
  journal_only: 'Journal only',
  final_only: 'Final only',
  late: 'Late',
};

const REASON: Record<Difference['reason'], string> = {
  corporate_action: 'Corporate action',
  halt: 'Trading halt',
  missing_bar: 'Missing bar',
  revised: 'Provisional bar revised',
  late: 'Late decision',
  unexplained: 'Unexplained',
};

type Fill = Reconciliation['fills'][number];
const KIND: Record<Fill['kind'], string> = {
  open: 'at the open',
  close: 'at the close',
  stop: 'at a stop',
  limit: 'at a limit',
};

const VERDICT: Record<Reconciliation['limits'][number]['verdict'], string> = {
  through: 'Traded through',
  touched: 'Touched only',
  not_reached: 'Not reached',
  not_checked: 'Not checked',
};

/** bps; signed for a shortfall (positive: the market was worse), else its size. */
function bps(value: number | null | undefined, sign = false): string {
  return format(value != null && !sign ? Math.abs(value) : value, 'bps', { signed: sign });
}

function decision(row: JournalRow | null | undefined): string {
  if (row == null) return '—';
  const what = row.kind === 'fill' ? `filled (${row.action ?? ''})` : (row.action ?? row.kind);
  const units = row.units != null && row.units !== 0 ? ` ${unitsText(Math.abs(row.units))}` : '';
  return `${what}${units}${row.price != null ? ` at ${price(row.price)}` : ''}`;
}

/**
 * A forward agent's (an account's) reconciliation (AG3, ADR 0092): its journal against a run on the
 * final data, each difference with one reason or unexplained; the fills against SIP's quotes and
 * the auctions; the limit orders against the tape; the slippage measured and a proposal that
 * changes nothing by itself. ``when`` shows a bar in the display zone.
 */
export function ReconciliationTab({
  id,
  when,
  account = false,
}: {
  id: string;
  when: (t: number) => string;
  /** An account reconciles by itself once a day; a forward paper agent only on Reconcile now. */
  account?: boolean;
}) {
  const zone = useDisplayTimeZone();
  const held = useReconciliation(id);
  const reconcile = useReconcile(id);
  const profiles = useProfiles().data;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const r = held.data;
  const profile = profiles?.find((p) => p.id === r?.costs.profile)?.label ?? r?.costs.profile;
  const paying = r?.costs.rows.filter((c) => c.kind !== 'limit').reduce((n, c) => n + c.fills, 0);
  const own = r?.differences.filter((d) => d.follows == null && d.reason !== 'unexplained').length;

  const now = () => {
    setBusy(true);
    setError(null);
    reconcile().then(
      () => {
        setBusy(false);
      },
      (e: unknown) => {
        setBusy(false);
        setError(errorText(e));
      },
    );
  };

  return (
    <div className={styles.reconciliation}>
      <div className={styles.actions}>
        <Button
          disabled={busy}
          title={`Compare the journal with a run on the final data now${account ? ' (it also runs once a day, 16 minutes after the close)' : ''}`}
          onClick={now}
        >
          {busy ? 'Reconciling…' : 'Reconcile now'}
        </Button>
        {r != null && (
          <span className={styles.muted}>
            To {when(r.cursor)}, made <EventTime time={Date.parse(r.made_at) / 1000} />: {r.same}{' '}
            the same, {r.differences.length} different ({own} with a cause of their own,{' '}
            {r.consequences} following one), {r.unexplained} unexplained.
          </span>
        )}
      </div>
      {error !== null && (
        <p className={research.error} role="alert">
          {error}
        </p>
      )}
      {held.isError && (
        <p className={research.error} role="alert">
          {errorText(held.error)}
        </p>
      )}
      {r === null && (
        <p className={research.note}>
          {account
            ? 'Not reconciled yet: it runs once a day, 16 minutes after a session closes, or now.'
            : 'Not reconciled yet: press Reconcile now.'}
        </p>
      )}
      {r != null && (
        <>
          {!r.tape && (
            <p className={research.note}>
              No SIP access: the Alpaca keys are not set, so the fills and the limit orders are not
              checked against the market.
            </p>
          )}
          <section aria-label="Costs" className={styles.costs}>
            <h3>Costs</h3>
            {r.costs.rows.map((c) => (
              <p key={c.kind}>
                Slippage {KIND[c.kind]}: assumed {bps(c.assumed)}, measured{' '}
                {c.measured != null
                  ? `${bps(c.measured)} (mean of ${String(c.fills)} fills, median ${bps(c.median)})`
                  : '— (no quote)'}
                {c.auction != null &&
                  `; at the auction ${bps(c.auction, true)} (${String(c.auction_fills)} fills)`}
              </p>
            ))}
            <p>
              {r.costs.proposed != null
                ? `Proposed: slippage ${bps(r.costs.proposed)} for ${profile ?? ''}. Nothing changes until you edit the profile’s costs.`
                : `A proposal needs ${String(r.costs.needs)} fills at the open, the close or a stop with a quote (${String(paying ?? 0)} so far).`}
            </p>
          </section>
          {r.differences.length > 0 ? (
            <table className={styles.table} aria-label="Differences">
              <thead>
                <tr>
                  <th scope="col">#</th>
                  <th scope="col">Bar</th>
                  <th scope="col">Symbol</th>
                  <th scope="col">What</th>
                  <th scope="col">Reason</th>
                  <th scope="col">Journal</th>
                  <th scope="col">Final data</th>
                  <th scope="col">Evidence</th>
                </tr>
              </thead>
              <tbody>
                {r.differences.map((d) => {
                  const row = d.journal ?? d.final;
                  return (
                    <tr key={d.n}>
                      <th scope="row">{d.n}</th>
                      <td>{d.bar != null ? when(d.bar) : ''}</td>
                      <td>{row?.symbol ? symbolName(row.symbol) : ''}</td>
                      <td>{WHAT[d.what]}</td>
                      <td className={d.reason === 'unexplained' ? styles.warn : undefined}>
                        {REASON[d.reason]}
                        {d.follows != null && ` (follows #${String(d.follows)})`}
                      </td>
                      <td>{decision(d.journal)}</td>
                      <td>{decision(d.final)}</td>
                      <td>{d.evidence}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          ) : (
            <p className={research.note}>Every decision is the same on the final data.</p>
          )}
          {r.fills.length > 0 && (
            <table className={styles.table} aria-label="Fill realism">
              <thead>
                <tr>
                  <th scope="col">Bar</th>
                  <th scope="col">Symbol</th>
                  <th scope="col">Fill</th>
                  <th scope="col">Engine</th>
                  <th scope="col">SIP quote</th>
                  <th scope="col">Shortfall</th>
                  <th scope="col">Auction</th>
                  <th scope="col">vs auction</th>
                </tr>
              </thead>
              <tbody>
                {r.fills.map((f) => (
                  <tr key={`${f.strategy} ${f.symbol} ${String(f.bar_time)} ${f.action}`}>
                    <td>{when(f.bar_time)}</td>
                    <td>{symbolName(f.symbol)}</td>
                    <td>
                      {f.buy ? 'buy' : 'sell'} {KIND[f.kind]}
                    </td>
                    <td>{price(f.price)}</td>
                    <td
                      title={
                        f.moment != null
                          ? `The ${f.buy ? 'ask' : 'bid'} at ${formatBarTime(f.moment, zone)}`
                          : undefined
                      }
                    >
                      {f.quote != null ? price(f.quote) : (f.note ?? '—')}
                    </td>
                    <td>{bps(f.shortfall, true)}</td>
                    <td>{f.auction != null ? price(f.auction) : ''}</td>
                    <td>{f.auction_shortfall != null ? bps(f.auction_shortfall, true) : ''}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {r.limits.length > 0 && (
            <table className={styles.table} aria-label="Limit orders on the tape">
              <thead>
                <tr>
                  <th scope="col">Placed</th>
                  <th scope="col">Symbol</th>
                  <th scope="col">Limit</th>
                  <th scope="col">Ended</th>
                  <th scope="col">Bars</th>
                  <th scope="col">The tape</th>
                  <th scope="col">Beyond (units)</th>
                </tr>
              </thead>
              <tbody>
                {r.limits.map((l) => (
                  <tr key={`${l.strategy} ${l.symbol} ${String(l.placed)}`}>
                    <td>{when(l.placed)}</td>
                    <td>{symbolName(l.symbol)}</td>
                    <td>
                      {l.buy ? 'buy' : 'sell'} at {price(l.price)}
                    </td>
                    <td>{l.ended}</td>
                    <td>{l.bars}</td>
                    <td title={l.note ?? undefined}>{VERDICT[l.verdict]}</td>
                    <td>{l.beyond != null ? unitsNumber(l.beyond) : ''}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
    </div>
  );
}
