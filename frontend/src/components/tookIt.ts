import { isIntraday } from '../api/bars.ts';
import type { ShadowTrade } from '../api/followUps.ts';
import { intervalSeconds } from '../chart/syncTime.ts';

/**
 * DT13's window in bars (1 to 250) for a follow-up's horizon (NT4): a horizon in sessions on
 * intraday bars is that many sessions' bars. shortcut: a regular US session (6.5 hours) for every
 * market; a crypto day has more bars, which the cap of 250 mostly hides.
 */
export function windowBars(t: Pick<ShadowTrade, 'interval' | 'plan'>): number {
  const perSession =
    t.plan.by_days && isIntraday(t.interval) ? Math.ceil(23_400 / intervalSeconds(t.interval)) : 1;
  return Math.max(1, Math.min(t.plan.horizon * perSession, 250));
}
