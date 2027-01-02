import type { AccountView } from '../api/accounts.ts';
import type { JournalRow, Ticket } from '../api/agents.ts';
import { format } from '../components/formatNumber.ts';
import { symbolName } from '../components/symbolName.ts';

/**
 * A recommendation's ticket in words (AG1b, ADR 0089): its action, the order in one sentence, the
 * list's one line. Every number is the backend's; nothing here computes a size or a level.
 */

type Action = Ticket['action'];
type Order = NonNullable<Ticket['order']>;

const ACTIONS: Record<Action, string> = {
  buy: 'Buy',
  sell_short: 'Sell short',
  reverse: 'Reverse',
  close: 'Close',
  hold: 'Hold',
};

/** A journal row's Action cell; a version row's (ADR 0332) is what changed, before → after. */
export const rowAction = ({ kind, action, detail }: JournalRow) =>
  kind === 'version'
    ? `${String(detail?.['id'])} ${String(detail?.['from'])} → ${String(detail?.['to'])}`
    : (action ?? '');

export const ORDER_KINDS: Record<Order['kind'], string> = {
  market: 'market',
  limit: 'limit',
  stop: 'stop',
  stop_limit: 'stop-limit',
  limit_on_open: 'limit on the open',
  limit_on_close: 'limit on the close',
};

/** Why the model closes, as the ticket says it. */
const REASONS: Record<string, string> = {
  exit: 'its exit rule fired',
  time: 'its time stop',
  opposite: 'the other side’s entry',
  session: 'the session’s end',
};

/** Why an entry has no size: each cause `_units` of backend/app/backtest/engine.py has. */
export const NO_SIZE =
  'the capital buys no unit, or a number the size needs is not known yet (the volatility forecast for a size by volatility, the VaR under a VaR cap, the stop for a size by risk)';
export const price = (value: number) => format(value, 'price');
export const money = (value: number) => format(value, 'money', { currency: '$' });
/** Shekels (AG2): "₪103,250.00", signed when ``sign`` ("+₪1,200.00", "−₪350.00"). With the
 *  day's ₪ per $ (a summary card, DEF5): in the home currency, the other in brackets when
 *  Settings › Currency says so. */
export const shekels = (value: number, sign = false, rate?: number | null) =>
  format(value, 'money', { currency: '₪', signed: sign, rate, brackets: rate !== undefined });

/** Whole units for a stock (no fraction), else a crypto's quantity to 4 significant digits (UX4:
 *  0.012345 → "0.01235 units"). */
export function unitsText(units: number): string {
  return `${unitsNumber(units)} ${Number.isInteger(units) ? 'shares' : 'units'}`;
}

/** The number alone, for a table column whose header names the unit (UX10). */
export const unitsNumber = (units: number) =>
  format(units, Number.isInteger(units) ? 'count' : 'quantity', { crypto: true, yours: true });

/** A ticket's action as a badge's tone (UX3): buy up, sell short and close down. */
export const actionTone = (action: Ticket['action']): 'up' | 'down' | 'neutral' =>
  action === 'buy' ? 'up' : action === 'sell_short' || action === 'close' ? 'down' : 'neutral';

/** The list's word for the ticket: an order still resting since an earlier close is waiting. */
export function actionWord(t: Ticket): string {
  return t.order?.waiting === true && t.action !== 'close' ? 'Waiting' : ACTIONS[t.action];
}

/** "Buy · limit": the status badge. */
export function badgeText(t: Ticket): string {
  const kind = t.order ? ` · ${ORDER_KINDS[t.order.kind]}` : '';
  return `${ACTIONS[t.action]}${kind}`;
}

/** Where an entry's price may fill: a limit at it or better, a stop at it or worse. */
function priceText(order: Order, side: number): string {
  const p = order.price;
  if (p === null) return 'at the next open';
  const better = side === 1 ? 'or lower' : 'or higher';
  const worse = side === 1 ? 'or higher' : 'or lower';
  switch (order.kind) {
    case 'limit':
      return `at ${price(p)} ${better}`;
    case 'stop':
      return `from a stop at ${price(p)} (${worse})`;
    case 'stop_limit':
      return `from a stop at ${price(p)}, limit ${price(order.limit ?? p)}`;
    case 'limit_on_open':
      return `in the opening auction, at ${price(p)} ${better}`;
    case 'limit_on_close':
      return `in the closing auction, at ${price(p)} ${better}`;
    default:
      return 'at the next open';
  }
}

const sideWord = (side: number) => (side === 1 ? 'long' : 'short');

/** The key line: the order in one sentence. */
export function keyLine(t: Ticket): string {
  const name = symbolName(t.symbol);
  const held = t.held ? `the ${t.held.side} ${name}` : name;
  if (t.action === 'hold') return `Hold ${held}`;
  if (t.action === 'close') return `Close ${held} at the next open`;
  const order = t.order;
  if (order === null) return name;
  const verb = t.side === 1 ? 'buy' : 'sell short';
  const units = t.size ? `${unitsNumber(t.size.units)} ` : '';
  const entry = `${verb} ${units}${name} ${priceText(order, t.side)}`;
  return t.action === 'reverse'
    ? `Close ${held} at the next open, then ${entry}`
    : entry.replace(/^./, (c) => c.toUpperCase());
}

/** How long a priced order rests. */
export function validText(order: Order): string {
  switch (order.time_in_force) {
    case 'day':
      return 'the day';
    case 'bars':
      return `${String(order.bars ?? 1)} bars`;
    case 'gtc':
      return 'until cancelled';
    default:
      return 'the next open';
  }
}

/** The summary under the key line: the exits, the money at risk, how long the order lives. */
export function summaryLine(t: Ticket): string {
  const e = t.exits;
  const targets = [e?.target, e?.second_target].filter((x): x is number => x != null);
  return [
    ...(e?.stop != null ? [`stop ${price(e.stop)}`] : []),
    ...(targets.length > 0
      ? [`${targets.length > 1 ? 'targets' : 'target'} ${targets.map(price).join(' and ')}`]
      : []),
    ...(e?.trailing != null ? [`trailing stop ${price(e.trailing)}`] : []),
    ...(t.size?.risk != null ? [`${money(t.size.risk)} at risk`] : []),
    ...(t.order && t.action !== 'close' && t.order.price != null
      ? [`valid ${validText(t.order)}`]
      : []),
    ...(t.action === 'close' ? [REASONS[t.reason] ?? t.reason] : []),
    ...(t.unsized ? [`no size: ${NO_SIZE}`] : []),
  ]
    .join(' · ')
    .replace(/^./, (c) => c.toUpperCase());
}

/** What a ticket's `expected_value` is: a close leaves no position, so the fee alone. */
export const valueTerm = (t: Ticket) =>
  t.action === 'close' ? 'Fee to get out' : 'Expected value after costs';

/** The list's one line of the order. */
export function listLine(t: Ticket, when: (time: string | number) => string): string {
  if (t.action === 'hold' && t.held) {
    const stop = t.exits?.stop != null ? ` · stop ${price(t.exits.stop)}` : '';
    return `${t.held.side === 'long' ? 'Long' : 'Short'} since ${when(t.held.entry_time)}${stop}`;
  }
  if (t.action === 'close') return `Market at the next open · ${REASONS[t.reason] ?? t.reason}`;
  const order = t.order;
  const kind = order?.price != null ? `${ORDER_KINDS[order.kind]} ${price(order.price)}` : 'market';
  return [
    kind.replace(/^./, (c) => c.toUpperCase()),
    ...(t.exits?.stop != null ? [`stop ${price(t.exits.stop)}`] : []),
    ...(t.size ? [unitsText(t.size.units)] : []),
    ...(t.action === 'reverse' ? [`closes the ${sideWord(-t.side)} first`] : []),
  ].join(' · ');
}

/** A daily or longer bar's epoch time as its UTC day ('YYYY-MM-DD', as /api/bars sends one): its
 *  hour would only be midnight UTC in the display zone. An intraday one, or a day, as it is. */
export function barDay(time: string | number, intraday: boolean): string | number {
  return typeof time === 'number' && !intraday
    ? new Date(time * 1000).toISOString().slice(0, 10)
    : time;
}

/** "+0.62%" (a percent, signed); null: "—". */
export const signedPercent = (value: number | null | undefined) =>
  format(value, 'percent', { signed: true });

const PRICES = new Set([
  'close',
  'order_price',
  'order_limit',
  'reference',
  'stop',
  'target',
  'second_target',
  'trailing',
  'break_even',
  'entry_price',
]);
const SIGNED = new Set(['expected', 'expected_value', 'held_change']);
const REGIME_WORDS: Record<string, string> = {
  trend: 'trending',
  random: 'a random walk',
  reversion: 'mean-reverting',
};

/** One fact of a ticket as its card shows it (AG7's Why fills Claude's `{fact}` with it). */
export function factText(key: string, value: number | string | boolean): string {
  if (typeof value === 'boolean') return value ? 'yes' : 'no';
  if (typeof value === 'string') {
    const words: Record<string, string | undefined> =
      key === 'order_kind'
        ? ORDER_KINDS
        : key === 'action'
          ? ACTIONS
          : key === 'regime'
            ? REGIME_WORDS
            : REASONS;
    return words[value] ?? value;
  }
  if (PRICES.has(key)) return price(value);
  if (['capital', 'value', 'risk'].includes(key)) return money(value);
  if (key === 'units') return unitsText(value);
  if (SIGNED.has(key)) return signedPercent(value);
  if (key === 'p_up' || key === 'first_share') return format(value, 'percent');
  if (key === 'deflated_sharpe') return format(value, 'ratio');
  if (key.includes('brier')) return format(value, 'stat');
  if (key === 'news_ratio') return `${format(value, 'ratio')}×`;
  return format(value, Number.isInteger(value) ? 'count' : 'number');
}

/** Claude's words with each `{fact}` filled from the card (the backend checked that each is one). */
export function filledText(text: string, facts: Record<string, number | string | boolean>): string {
  return text.replace(/\{([a-z_]+)\}/g, (all, key: string) => {
    const value = facts[key];
    return value === undefined ? all : factText(key, value);
  });
}

type Pending = AccountView['pending'][number];

function verb({ action, side }: Pending): string {
  if (action === 'open') return side === 1 ? 'buys' : 'sells short';
  return { buy: 'buys', sell: 'sells', close: 'closes', reverse: 'reverses' }[action];
}

/** What an account does at the next open, or at an order's price; null: nothing (an order that
 *  filled at this session's open waits no more). */
export function ordersText(pending: readonly Pending[]): string | null {
  const said = new Map<string, string[]>();
  for (const o of pending) {
    if (o.filled !== null) continue;
    const when = o.price == null ? 'at the next open' : `at ${price(o.price)}`;
    const key = `${verb(o)}|${when}`;
    said.set(key, [...(said.get(key) ?? []), symbolName(o.symbol)]);
  }
  const parts = [...said].map(([key, symbols]) => key.replace('|', ` ${symbols.join(', ')} `));
  return parts.length === 0 ? null : `${parts.join('; ')}.`;
}
