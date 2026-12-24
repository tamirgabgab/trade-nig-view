import {
  carryLook,
  colorOf,
  combined,
  followWatcher,
  nameOf,
  NO_LOOK,
  restyled,
  useLaneLooks,
  type LaneLook,
} from './laneLooks.ts';
import { useLaneStore } from './laneStore.ts';
import { usePlaneStore } from './planeStore.ts';
import { useSchematicStore } from './schematicStore.ts';

const lanesOf = (look: LaneLook) =>
  Object.entries(look.buses).map(([n, bus]) => [n, bus.lanes] as const);

beforeEach(() => {
  useLaneLooks.setState({ looks: {} });
});

describe('the looks of the Logic analyzer’s lanes (LK9b)', () => {
  it('names and colours a lane or a bus, and takes them off', () => {
    const label = 'as written';
    let look = combined(NO_LOOK, 2, [2, 3]);
    look = restyled(look, -1, { name: 'Entry', color: '#111111' });
    look = restyled(look, 5, { name: 'Dip' });
    expect([-1, 5, 6].map((id) => nameOf(look, { id, label }))).toEqual(['Entry', 'Dip', label]);
    // the nearest colour over a lane, its own first
    expect(colorOf(look, { id: 2, under: [-1] })).toBe('#111111');
    look = restyled(look, 1, { color: '#222222' });
    expect(colorOf(look, { id: 2, under: [-1, 1] })).toBe('#222222');
    expect(colorOf(restyled(look, 2, { color: '#333333' }), { id: 2, under: [1] })).toBe('#333333');
    expect(colorOf(look, { id: 5, under: [] })).toBeNull();
    expect(restyled(look, 5, { name: null }).names).toEqual({ '-1': 'Entry' });
  });

  it('a lane is in one bus, and a bus of one lane is none', () => {
    let look = combined(NO_LOOK, 2, [2, 3]);
    look = combined(look, 5, [5, 6, 7]);
    expect(lanesOf(look)).toEqual([
      ['1', [2, 3]],
      ['2', [5, 6, 7]],
    ]);
    // 7 moves to the first; then 6 too, and the second is none
    look = combined(look, -1, [2, 3, 7]);
    expect(lanesOf(look)[1]).toEqual(['2', [5, 6]]);
    expect(lanesOf(combined(look, -1, [2, 3, 7, 6]))).toEqual([['1', [2, 3, 7, 6]]]);
  });

  it('a split bus takes its name and colour with it, and the others keep their numbers', () => {
    let look = combined(combined(NO_LOOK, 2, [2, 3]), 5, [5, 6]);
    look = restyled(look, -1, { name: 'Entry' });
    look = restyled(look, -2, { name: 'Exit', color: '#111111' });
    look = restyled(look, 2, { name: 'Dip' });
    look = combined(look, -1, []);
    expect(look).toEqual({
      names: { '2': 'Dip', '-2': 'Exit' },
      colors: { '-2': '#111111' },
      buses: { '2': { lanes: [5, 6], format: 'bits' } },
    });
  });

  it('keeps the newest hundred rules', () => {
    const { setLook } = useLaneLooks.getState();
    const look = { ...NO_LOOK, names: { '1': 'A' } };
    for (let k = 0; k <= 100; k++) setLook(`watcher:${String(k)}`, look);
    const rules = Object.keys(useLaneLooks.getState().looks);
    expect([rules.length, rules[0], rules.at(-1)]).toEqual([100, 'watcher:1', 'watcher:100']);
  });

  it('goes with a deleted watcher that is put back, and so do the panels that show it', () => {
    const { setLook } = useLaneLooks.getState();
    const look = { ...NO_LOOK, names: { '1': 'Dip' } };
    setLook('watcher:w1', look);
    useLaneStore.getState().open({ kind: 'watcher', alertId: 'w1' });
    useSchematicStore.getState().show({ kind: 'watcher', alertId: 'w2' });
    followWatcher('w1', 'w9');
    expect(useLaneLooks.getState().looks).toEqual({ 'watcher:w9': look });
    expect(useLaneStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w9' });
    expect(useSchematicStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w2' });
    expect(usePlaneStore.getState().target).toEqual({ kind: 'pair' });
  });

  it('folds stay while an expression’s numbers change, and start again on another one', () => {
    const lanes = useLaneStore.getState();
    lanes.open({ kind: 'expression', uid: 'e1' });
    lanes.toggle(2);
    carryLook('e1', 'close > 1', 'close > 2');
    carryLook('e2', 'close > 1', 'open > 1 or close > 1'); // another indicator's
    expect(useLaneStore.getState().toggled).toEqual([2]);
    carryLook('e1', 'close > 2', 'open > 1 or close > 1');
    expect(useLaneStore.getState()).toMatchObject({
      target: { kind: 'expression', uid: 'e1' },
      toggled: [],
    });
  });

  it('goes with an expression whose numbers change, and not with another one', () => {
    const { setLook } = useLaneLooks.getState();
    const look = { ...NO_LOOK, names: { '1': 'Dip' } };
    setLook('expression:rsi(14) < 45 and close > open', look);
    carryLook('e1', 'rsi(14) < 45 and close > open', 'close > open and rsi(14) < 45');
    carryLook('e1', 'rsi(14) < 45 and close > open', 'rsi(9) < 40.5 and close > open');
    carryLook('e1', 'close > 1', 'close > 2'); // it has none
    expect(useLaneLooks.getState().looks).toEqual({
      'expression:rsi(14) < 45 and close > open': look,
      'expression:rsi(9) < 40.5 and close > open': look,
    });
    // one that has a look of its own keeps it
    const other = { ...NO_LOOK, names: { '1': 'Low' } };
    setLook('expression:rsi(5) < 45 and close > open', other);
    carryLook('e1', 'rsi(14) < 45 and close > open', 'rsi(5) < 45 and close > open');
    expect(useLaneLooks.getState().looks['expression:rsi(5) < 45 and close > open']).toEqual(other);
  });

  it('tuning a number leaves one copy, and coming back brings the newest look', () => {
    const { setLook } = useLaneLooks.getState();
    const named = (name: string) => ({ ...NO_LOOK, names: { '1': name } });
    const text = (k: number) => `close > sma(${String(k)})`;
    const looks = () => useLaneLooks.getState().looks;
    setLook('watcher:w1', named('Kept'));
    setLook(`expression:${text(50)}`, named('Above'));
    for (let k = 51; k < 200; k++) carryLook('e1', text(k - 1), text(k));
    expect(looks()).toEqual({
      'watcher:w1': named('Kept'),
      [`expression:${text(50)}`]: named('Above'),
      [`expression:${text(199)}`]: named('Above'),
    });
    // past an expression with a look of its own: that one is left as it is
    setLook(`expression:${text(200)}`, named('Long'));
    carryLook('e1', text(199), text(200));
    expect(looks()[`expression:${text(200)}`]).toEqual(named('Long'));
    expect(looks()[`expression:${text(199)}`]).toBeUndefined();
    // renamed on the way and back; then a name taken off is off there too
    carryLook('e1', text(50), text(60));
    setLook(`expression:${text(60)}`, named('Low'));
    carryLook('e1', text(60), text(50));
    expect(looks()[`expression:${text(50)}`]).toEqual(named('Low'));
    carryLook('e1', text(50), text(60));
    setLook(`expression:${text(60)}`, NO_LOOK);
    carryLook('e1', text(60), text(50));
    expect(Object.keys(looks())).toEqual(['watcher:w1', `expression:${text(200)}`]);
  });
});
