import type { Usage } from '../api/assistant.ts';
import { format } from '../components/formatNumber.ts';

/** "about $0.04 · 2 rounds · 1,234 in · 567 out · 8,900 from cache": an estimate from list prices. */
export function costText(u: Usage): string {
  const cost =
    u.cost_usd === null
      ? 'cost unknown'
      : `about ${format(u.cost_usd, 'money', { currency: '$' })}`;
  const rounds = `${format(u.calls, 'count')} ${u.calls === 1 ? 'round' : 'rounds'}`;
  return [
    cost,
    rounds,
    `${format(u.input_tokens, 'count')} in`,
    `${format(u.output_tokens, 'count')} out`,
    `${format(u.cache_read_tokens, 'count')} from cache`,
  ].join(' · ');
}
