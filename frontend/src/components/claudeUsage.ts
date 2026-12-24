import type { Usage } from '../api/assistant.ts';
import { format, formatPrice } from './formatNumber.ts';

/** What an answer cost: "9,120 in · 2,840 out · 3,000 from cache · about $0.09 · Claude Opus
 * 5.5 · corrected once" (the cost estimated from list prices; `label` names the model). */
export function usageText(u: Usage, label: string): string {
  const cost =
    u.cost_usd === null
      ? ''
      : u.cost_usd < 0.01
        ? ' · under $0.01'
        : ` · about ${format(u.cost_usd, 'money', { currency: '$' })}`;
  const tokens = `${formatPrice(u.input_tokens, 0)} in · ${formatPrice(u.output_tokens, 0)} out`;
  const cached = `${formatPrice(u.cache_read_tokens, 0)} from cache`;
  return `${tokens} · ${cached}${cost} · ${label}${u.calls > 1 ? ' · corrected once' : ''}`;
}
