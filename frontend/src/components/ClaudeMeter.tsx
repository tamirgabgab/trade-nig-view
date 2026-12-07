import { useEffect } from 'react';

import { useClaudeMonth, type ClaudeMonth } from '../api/assistant.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import f from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import styles from './StrategyPanel.module.css';

const dollars = (v: number) => format(v, 'money', { currency: '$' });

/** "This month: $0.42 of $20.00 · 7 calls" (an estimate from list prices). */
function monthText(m: ClaudeMonth): string {
  const spent = `${m.at_least ? 'at least ' : ''}${dollars(m.cost_usd)}`;
  const of = m.budget_usd === null ? '' : ` of ${dollars(m.budget_usd)}`;
  return `This month: ${spent}${of} · ${format(m.calls, 'count')} ${m.calls === 1 ? 'call' : 'calls'}`;
}

/**
 * The month's Claude spend under a Claude button (DEF7, ADR 0134), read again when an answer
 * comes back (`pending` turns false). Above the budget no call goes: it says so.
 */
export function ClaudeMeter({ pending }: { pending: boolean }) {
  const month = useClaudeMonth(useSettingsStore((s) => s.claude.budget_usd));
  const { refetch } = month;
  useEffect(() => {
    if (!pending) void refetch();
  }, [pending, refetch]);
  const m = month.data;
  if (m === undefined) return null;
  return m.blocked ? (
    <p className={styles.error} role="alert">
      This month’s Claude budget ({dollars(m.budget_usd ?? 0)}) is spent: no call to Claude until
      next month, or raise it in Settings › Claude.
    </p>
  ) : (
    <p className={f.note}>{monthText(m)}</p>
  );
}
