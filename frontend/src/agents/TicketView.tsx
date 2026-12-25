import type { Board, Ticket } from '../api/agents.ts';
import { isIntraday } from '../api/bars.ts';
import type { Schemas } from '../api/client.ts';
import type { SymbolForward } from '../api/evaluation.ts';
import { MODELS, type TicketFilter } from '../api/metaFilter.ts';
import { formatDay } from '../components/calendar.ts';
import { formatBarTime } from '../components/formatClock.ts';
import { format, formatPrice } from '../components/formatNumber.ts';
import { symbolName } from '../components/symbolName.ts';
import { Term } from '../components/Term.tsx';
import styles from './Agents.module.css';
import { TicketCheck } from './TicketCheck.tsx';
import { TicketWhy } from './TicketWhy.tsx';
import {
  actionTone,
  badgeText,
  barDay,
  keyLine,
  money,
  NO_SIZE,
  ORDER_KINDS,
  price,
  signedPercent,
  summaryLine,
  unitsText,
  validText,
} from './ticketText.ts';
import { Button } from '../components/Button.tsx';
import { familyVerdict } from '../components/familyText.ts';
import { Badge } from '../components/Badge.tsx';

type SymbolEvidence = Schemas['SymbolEvidence'];

const REGIMES: Record<string, string> = {
  trend: 'Trending',
  random: 'Random walk',
  reversion: 'Mean-reverting',
};

/** Any exit level or time stop set. */
const exitSet = (e: NonNullable<Ticket['exits']>) =>
  [e.stop, e.target, e.second_target, e.trailing, e.break_even, e.time_stop_bars].some(
    (x) => x != null,
  );

/** A row of a ticket's section: its value, or a dash where the model gives none. */
function Row({ term, value }: { term: string; value: string | null | undefined }) {
  return (
    <>
      <dt>
        <Term>{term}</Term>
      </dt>
      <dd>{value ?? '—'}</dd>
    </>
  );
}

/** Its out-of-sample record against the record its Sharpe needs (MinTRL), in years. */
function trackText(e: SymbolEvidence): string | null {
  const perYear = e.bars_per_year;
  if (e.track_bars === null || perYear === null || perYear <= 0) return null;
  const years = (bars: number) => `${format(bars / perYear, 'number')} years`;
  // No MinTRL: none is long enough when the Sharpe is not above its trials' best (a DSR of at
  // most 0.5), else it was not measured (a row run before AG1b).
  const needs =
    e.min_track_bars !== null
      ? `needs ${years(e.min_track_bars)}`
      : e.deflated_sharpe !== null && e.deflated_sharpe <= 0.5
        ? 'no length is enough'
        : 'its need not measured';
  return `${years(e.track_bars)}; ${needs}`;
}

/** Its closed trades in the live account (AG5): a record, not yet evidence under 20. */
function forwardText(f: { account: string; symbol: SymbolForward | null } | null): string {
  if (f === null) return 'None yet: no live account on this model';
  const s = f.symbol;
  if (s === null || s.trades === 0) return `No trade closed yet in ${f.account}`;
  const trades = `${String(s.trades)} trade${s.trades === 1 ? '' : 's'}`;
  return `${trades} closed in ${f.account}, ${String(s.hits)} won, ${signedPercent(s.net)} net`;
}

/** The meta-label filter's line (AG6): take or pass on, at what P(earn), or why there is none. */
function filterText(f: TicketFilter): string {
  if (f.status === 'computing')
    return 'Its trades are being walked: the card below the recommendations';
  if (f.status === 'failed') return `None: ${f.note ?? 'no record'}`;
  if (f.model == null || f.model === 'none' || f.p == null) return `No filter: ${f.note ?? ''}`;
  const why = `P(earn) ${format(f.p, 'fraction')}, ${MODELS[f.model]}, EPV ${format(f.epv ?? 0, 'number')}`;
  return `${f.take === true ? 'Take' : 'Pass on'} (${why}); shown only`;
}

/** The relationships lab's line (QB5): the correlation with the sector ETF against its range. */
function relationText(r: NonNullable<Ticket['relation']>): string {
  if (r.state === 'no_range') return `No range yet against ${r.etf}`;
  const where = {
    break: 'a break',
    outside: 'below its range, not past the FDR',
    inside: 'inside',
  }[r.state];
  return `ρ ${format(r.rho, 'ratio')} with ${r.etf}, its range from ${format(r.lower, 'ratio')}: ${where} (the run of ${formatDay(r.as_of)}); shown only`;
}

/**
 * One recommendation as an order ticket (AG1b mock "ticket A"): the order in one sentence, then
 * its expected value beside the numbers that say how far its model is proven (BT5), its order,
 * exits and context beside its size, forecast and evidence. Every number is the backend's (`app.agent.recommend`).
 */
export function TicketView({
  ticket: t,
  board,
  zone,
  onChart,
  onModel,
  forward = null,
}: {
  ticket: Ticket;
  board: Board;
  zone: string;
  /** Its symbol's closed trades in the profile's live account on this model (AG5); null: none. */
  forward?: { account: string; symbol: SymbolForward | null } | null;
  onChart: () => void;
  onModel: () => void;
}) {
  const intraday = isIntraday(board.interval);
  const when = (time: string | number) => formatBarTime(barDay(time, intraday), zone);
  const { order, exits, size, held, forecast, news, evidence: e } = t;
  return (
    <article className={styles.ticket} aria-labelledby="ticket-title">
      <header className={styles.ticketHead}>
        <h2 id="ticket-title" className={styles.ticketTitle}>
          {symbolName(t.symbol)} <span className={styles.muted}>{t.name}</span>
        </h2>
        <Badge tone={actionTone(t.action)}>{badgeText(t)}</Badge>
        {t.in_sample && (
          <Badge tone="warning" title="This bar is within the data the model was chosen on">
            In-sample
          </Badge>
        )}
        {t.provisional && <Badge tone="warning">Bar not final yet</Badge>}
      </header>
      <p className={styles.key}>{keyLine(t)}</p>
      <p className={styles.muted}>{summaryLine(t)}</p>
      <p className={styles.muted}>
        As of the close of {when(t.time)}: {formatPrice(t.close, 2)}
      </p>
      {/* What it expects, beside how far its model is proven (BT5). */}
      <dl className={styles.list} aria-label="Key numbers">
        <Row term="Expected value after costs" value={signedPercent(t.expected_value)} />
        {e && (
          <>
            <Row
              term="Deflated Sharpe"
              value={
                e.deflated_sharpe != null
                  ? `${format(e.deflated_sharpe, 'ratio')} over ${String(e.trials)} trials`
                  : null
              }
            />
            <Row term="Track record" value={trackText(e)} />
            <Row
              term="Holdout, a year"
              value={
                e.holdout_return != null && e.holdout_hold_return != null
                  ? `${signedPercent(100 * e.holdout_return)} vs buy-and-hold ${signedPercent(100 * e.holdout_hold_return)}`
                  : null
              }
            />
          </>
        )}
      </dl>
      <div className={styles.sections}>
        <div>
          <section aria-labelledby="ticket-order">
            <h3 id="ticket-order">Order</h3>
            <dl className={styles.list}>
              {order ? (
                <>
                  <Row term="Type" value={ORDER_KINDS[order.kind]} />
                  {order.price != null && <Row term="Price" value={price(order.price)} />}
                  {order.limit != null && <Row term="Limit" value={price(order.limit)} />}
                  <Row
                    term="Valid"
                    value={order.price != null ? validText(order) : 'the next open'}
                  />
                  <Row term="Made at" value={when(order.placed)} />
                </>
              ) : (
                <Row term="Type" value="none: the position is kept" />
              )}
              {held && (
                <Row
                  term="Held"
                  value={`${held.side} since ${when(held.entry_time)} at ${price(held.entry_price)} (${signedPercent(100 * held.change)})`}
                />
              )}
            </dl>
          </section>
          <section aria-labelledby="ticket-exits">
            <h3 id="ticket-exits">Exits</h3>
            {exits && exitSet(exits) ? (
              <dl className={styles.list}>
                {exits.stop != null && <Row term="Stop" value={price(exits.stop)} />}
                {exits.target != null && <Row term="Target" value={price(exits.target)} />}
                {exits.second_target != null && (
                  <Row
                    term="Second target"
                    value={`${price(exits.second_target)} (the first closes ${format(exits.first_share, 'percent')})`}
                  />
                )}
                {exits.trailing != null && (
                  <Row term="Trailing stop" value={price(exits.trailing)} />
                )}
                {exits.break_even != null && (
                  <Row term="Stop to entry at" value={price(exits.break_even)} />
                )}
                {exits.time_stop_bars != null && (
                  <Row term="Time stop" value={`${String(exits.time_stop_bars)} bars`} />
                )}
              </dl>
            ) : (
              <p className={styles.muted}>
                {t.action === 'close'
                  ? 'None: the order closes the position.'
                  : 'None set: the model exits on its rules.'}
              </p>
            )}
          </section>
          <section aria-labelledby="ticket-context">
            <h3 id="ticket-context">Context</h3>
            <dl className={styles.list}>
              <Row term="Regime" value={t.regime ? REGIMES[t.regime] : null} />
              <Row
                term="Volatility percentile"
                value={
                  t.volatility_percentile != null ? format(t.volatility_percentile, 'count') : null
                }
              />
              <Row
                term="News"
                value={
                  news ? `${String(news.count)} headlines${news.unusual ? ' (unusual)' : ''}` : null
                }
              />
            </dl>
          </section>
        </div>
        <div>
          <section aria-labelledby="ticket-size">
            <h3 id="ticket-size">Size</h3>
            {size ? (
              <dl className={styles.list}>
                <Row
                  term={`Capital (1/${format(board.count, 'count')})`}
                  value={money(size.capital)}
                />
                <Row term="Units" value={unitsText(size.units)} />
                <Row term="Value" value={money(size.value)} />
                <Row term="At risk" value={size.risk != null ? money(size.risk) : null} />
              </dl>
            ) : (
              <p className={styles.muted}>
                {t.unsized
                  ? `No size: ${NO_SIZE}.`
                  : 'No new size: the order keeps or closes what is held.'}
              </p>
            )}
            <TicketCheck ticket={t} />
          </section>
          <section aria-labelledby="ticket-forecast">
            <h3 id="ticket-forecast">Forecast</h3>
            <dl className={styles.list}>
              <Row term="Horizon" value={forecast ? `${String(forecast.horizon)} bars` : null} />
              <Row term="Chance up" value={forecast ? format(forecast.p_up, 'percent') : null} />
              <Row
                term="Expected return"
                value={forecast ? signedPercent(forecast.expected) : null}
              />
              {t.filter != null && <Row term="Meta-label filter" value={filterText(t.filter)} />}
              {t.relation != null && (
                <Row term="Correlation with its sector" value={relationText(t.relation)} />
              )}
            </dl>
          </section>
          <section aria-labelledby="ticket-evidence">
            <h3 id="ticket-evidence">Evidence</h3>
            {e ? (
              <dl className={styles.list}>
                <Row
                  term="Its family"
                  value={
                    e.survives == null
                      ? null
                      : `${familyVerdict({ survives: e.survives })} against buy-and-hold`
                  }
                />
                <Row term="Forward record" value={forwardText(forward)} />
              </dl>
            ) : (
              <p className={styles.muted}>
                Saved before its evidence was kept: save the model again from its leaderboard.
              </p>
            )}
          </section>
        </div>
      </div>
      <TicketWhy key={`${t.symbol} ${t.time} ${t.action}`} ticket={t} board={board} />
      <footer className={styles.ticketFoot}>
        <Button onClick={onChart}>Open the chart</Button>
        <Button onClick={onModel}>Open the model in Strategy</Button>
        <span className={styles.muted}>
          {board.model} · data to {board.data_until === null ? '—' : formatDay(board.data_until)}
        </span>
      </footer>
    </article>
  );
}
