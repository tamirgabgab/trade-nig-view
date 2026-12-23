import type { Block, Template } from '../api/schematic.ts';
import { pinChoices } from './pinChoices.ts';

const edit = { ops: [], more: null, grows: false, spare: [] };
const pin = (takes: 'bool' | 'number', to: { block?: number; text?: string }) =>
  ({ name: '', text: null, block: null, takes, options: [], role: null, ...to }) as never;
const block = (b: Partial<Block>): Block =>
  ({
    op: 'and',
    label: '',
    text: '',
    kind: null,
    pins: [],
    params: [],
    edit,
    ...b,
  }) as unknown as Block;

/** Result ← (close > open) and _; the RSI is loose. */
const blocks = [
  block({ op: 'result', text: 'Result', pins: [pin('bool', { block: 1 })] }),
  block({
    text: 'close > open and _',
    pins: [pin('bool', { block: 2 }), pin('bool', {})],
  }),
  block({
    op: 'gt',
    text: 'close > open',
    pins: [pin('number', { text: 'close' }), pin('number', { text: 'open' })],
  }),
  block({ op: 'indicator', text: 'rsi(14)', kind: 'line' as never }),
];
const template = (t: Partial<Template>): Template => ({
  group: 'Gates',
  text: '',
  label: '',
  name: '',
  kind: 'bool',
  takes: [],
  ...t,
});
const templates = [
  template({ text: 'not _truth', label: 'not _', name: 'The opposite', takes: ['bool'] }),
  template({ group: 'Memory', text: 'held(_truth, 5)', label: 'held(_, 5)', takes: ['bool'] }),
  template({
    group: 'Compare',
    text: '_number1 > _number2',
    label: '_ > _',
    name: 'Above',
    takes: ['number', 'number'],
  }),
  template({
    group: 'Indicators',
    text: 'rsi(14)',
    label: 'rsi(14)',
    name: 'RSI',
    kind: 'number',
  }),
];
const list = (at: { block: number; pin: number }, query = '') =>
  pinChoices(at, blocks, [3], templates, query).map((g) => [g.label, ...g.items.map((i) => i.key)]);

describe('pinChoices (LK13)', () => {
  it('offers an empty input the fitting blocks, not one that it feeds', () => {
    expect(list({ block: 1, pin: 1 })).toEqual([
      ['Already in the drawing', 'block 2'], // not itself, nor the Result
      ['Gates', 'new not _truth'],
      ['Memory', 'new held(_truth, 5)'],
      ['Compare', 'new _number1 > _number2'],
    ]);
  });

  it('offers a wire what goes in between, and to be disconnected', () => {
    expect(list({ block: 1, pin: 0 }).slice(0, 3)).toEqual([
      ['On this wire, before what is there', 'between not _truth', 'between held(_truth, 5)'],
      ['This input', 'empty'],
      ['Instead: Gates', 'new not _truth'],
    ]);
    // a number: the loose RSI, the indicators, and nothing that takes a number and gives one
    expect(list({ block: 2, pin: 1 })).toEqual([
      ['Already in the drawing', 'block 3'],
      ['This input', 'empty'],
      ['Instead: Indicators', 'new rsi(14)'],
    ]);
  });

  it('puts the best match first, and what is typed: a number before the names', () => {
    expect(list({ block: 2, pin: 1 }, 'rsi')[0]).toEqual(['Already in the drawing', 'block 3']);
    expect(list({ block: 2, pin: 1 }, 'rsi').at(-1)).toEqual(['As typed', 'typed']);
    expect(list({ block: 2, pin: 1 }, '14')[0]).toEqual(['As typed', 'typed']);
    expect(list({ block: 1, pin: 1 }, 'above')).toEqual([
      ['Compare', 'new _number1 > _number2'],
      ['As typed', 'typed'],
    ]);
  });
});
