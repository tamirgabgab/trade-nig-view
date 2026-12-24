import { direction, inColor } from './formatNumber.ts';

/**
 * A gain, a loss or a change written in its colour (QW1): `value` says which way, `text` is how it
 * is written. An estimate with an interval beside it stays plain: a colour would read as evidence.
 */
export function Gain({ value, text }: { value: number | null | undefined; text: string }) {
  return <span data-dir={direction(value ?? null)}>{inColor(text)}</span>;
}
