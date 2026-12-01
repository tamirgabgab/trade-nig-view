import type { Halt } from '../api/halts.ts';
import { formatClock } from './formatClock.ts';

/** What the halt badge says of a halt (E8), and the line that tells it all. */
export function haltText(halt: Halt, delayS: number, zone: string): [string, string] {
  const label = halt.end !== null ? 'Resumed' : halt.kind === 'luld' ? 'LULD pause' : 'Halted';
  const at = (s: number) => formatClock(new Date(s * 1000), zone);
  const what = halt.kind === 'luld' ? 'LULD pause' : 'halt';
  const why = halt.reason ? ` (${halt.reason})` : '';
  const late = delayS > 0 ? `; the statuses come ${String(Math.round(delayS / 60))} min late` : '';
  const line =
    halt.end !== null
      ? `Resumed at ${at(halt.end)} after a ${what}${why} from ${at(halt.start)}${late}`
      : `${label}${why} since ${at(halt.start)}${late}`;
  return [label, line];
}
