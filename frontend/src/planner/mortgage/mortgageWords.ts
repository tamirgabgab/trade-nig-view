import type { MortgageOption, MortgageResult } from '../../api/mortgage.ts';
import { format } from '../../components/formatNumber.ts';
import { shekels } from '../plannerFormat.ts';

export const WAYS = { shorter: 'Repay and shorten', lower: 'Repay and lower' } as const;
const pct = (value: number) => format(value, 'percent');

/** The answer in one or two sentences. */
export function mortgageStory(result: MortgageResult, yearly: number): string {
  const [shorter, lower] = result.options;
  if (shorter === undefined || lower === undefined) return '';
  const against = (o: MortgageOption, name: string) =>
    o.bar === null
      ? `no return makes investing equal to ${name}`
      : `above ${pct(o.bar.nominal_pct)} a year investing leaves more than ${name}`;
  const more = ({ ahead }: MortgageOption) =>
    `${shekels(Math.abs(ahead))} ${ahead < 0 ? 'less' : 'more'}`;
  return (
    `After the account’s fees, ${against(shorter, 'a shorter loan')}, and ` +
    `${against(lower, 'lower payments')}. At ${pct(yearly)} a year it leaves ${more(shorter)} than ` +
    `the first and ${more(lower)} than the second.`
  );
}
