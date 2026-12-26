import type { Alert } from '../api/alerts.ts';
import { datesIn } from './calendar.ts';
import { plural } from './formatNumber.ts';
import { symbolName } from './symbolName.ts';

/** An alert and a watcher in words, as the Alerts tab and a symbol's page (WV7) list them. */

const HOW: Record<Alert['trigger'], string> = {
  once: 'only once',
  every: 'every time',
  rearm: 're-arms',
};

/** A watcher's symbols and bars (NT2). */
export function watching(a: Alert): string | null {
  const rule = a.body.rule;
  if (rule.kind !== 'watcher') return null;
  const who =
    rule.scope?.watchlist != null
      ? `watchlist ${rule.scope.watchlist}`
      : rule.scope?.universe === 'trading'
        ? 'the trading universe'
        : rule.scope?.universe === 'research'
          ? 'the research universe, nightly'
          : symbolName(a.symbol);
  const what =
    rule.strategy != null
      ? ` · strategies/${rule.strategy.name}.py, ${rule.strategy.side} entry`
      : rule.machine != null
        ? ` · a machine of ${plural(rule.machine.states.length, 'state')}`
        : '';
  return `${who} · ${rule.interval} bars${what}`;
}

/** Its state, when it rings, and how often it did. */
export function alertStatus(a: Alert): string {
  const state = a.expired
    ? 'Expired'
    : a.active
      ? a.disarmed
        ? 'Waiting for the price back'
        : 'Active'
      : a.fired > 0 && a.trigger === 'once'
        ? 'Fired'
        : 'Paused';
  const fired = a.fired > 0 ? ` · fired ${plural(a.fired, 'time')}` : '';
  const day = a.date === null ? '' : ` · on ${datesIn(a.date)}`;
  return `${state} · ${HOW[a.trigger]}${day}${fired}`;
}
