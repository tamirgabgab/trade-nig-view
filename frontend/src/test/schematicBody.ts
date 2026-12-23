/** `/api/schematic` for the tests: one expression cut as the backend cuts it, on any bars. */
import type { Block, Schematic, SchematicBody } from '../api/schematic.ts';

export const TEXT = 'latch(rsi(14) < 30, rsi(14) > 60) and close > sma(20)';

type Pins = readonly (number | string)[];

/** A block of `text`, at each of its places in `lines`; a pin is a block's id or a constant. */
export function blockOf(
  lines: readonly string[],
  op: string,
  text: string,
  pins: Pins = [],
  more: Partial<Block> = {},
): Block {
  const places = lines.flatMap((line, n) =>
    [...line.matchAll(new RegExp(text.replace(/[$()*+.?[\\\]^{|}]/g, '\\$&'), 'g'))].map((m) => ({
      line: n,
      start: m.index,
      end: m.index + text.length,
    })),
  );
  return {
    op,
    label: op,
    text,
    kind: null,
    pins: pins.map((p) =>
      typeof p === 'number'
        ? { block: p, read: true, options: [] }
        : { text: p, read: true, options: [] },
    ),
    places,
    ...more,
  };
}

/** The answer on two bars (`time`), the latch set on the first and cleared on the second. */
export function schematicOf(body: SchematicBody, time: (string | number)[] = []): Schematic {
  const lines = [body.of.kind === 'expression' ? body.of.text : TEXT];
  const n = time.length;
  const bits = (last: string) => ({ states: n === 0 ? null : last.padStart(n, '1') });
  const number = (label: string, last: number) => ({
    kind: 'number' as const,
    label,
    values: n === 0 ? null : time.map((_, i) => last - (n - 1 - i)),
  });
  const cut = (op: string, text: string, pins?: Pins, more?: Partial<Block>) =>
    blockOf(lines, op, text, pins, more);
  return {
    interval: body.of.kind === 'expression' ? body.of.interval : '1D',
    adjusted: true,
    extended: false,
    time,
    closed: n,
    lines,
    blocks: [
      cut('rsi', 'rsi(14)', [], number('rsi(14)', 48)),
      cut('<', 'rsi(14) < 30', [0, '30'], bits('0')),
      cut('>', 'rsi(14) > 60', [0, '60'], bits('0')),
      {
        ...cut('latch', 'latch(rsi(14) < 30, rsi(14) > 60)', [1, 2], bits('-')),
        pins: [
          { block: 1, read: true, role: 'S', options: [] },
          { block: 2, read: true, role: 'R', options: [] },
        ],
      },
      cut('close', 'close', [], number('close', 23)),
      cut('sma', 'sma(20)', [], number('sma(20)', 24)),
      cut('>', 'close > sma(20)', [4, 5], bits('0')),
      cut('and', TEXT, [3, 6], bits('0')),
    ],
    root: 7,
    loose: [],
  };
}
