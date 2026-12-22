import {
  busAt,
  colorOf,
  combined,
  nameOf,
  NO_LOOK,
  restyled,
  useLaneLooks,
  type LaneBus,
} from './laneLooks.ts';

const bus = (...lanes: string[]): LaneBus => ({ lanes, format: 'bits', name: null, color: null });
const lanesOf = (look: { buses: LaneBus[] }) => look.buses.map((b) => b.lanes);

describe('the looks of the Logic analyzer’s lanes (LK9b)', () => {
  it('reads a bus from its key only', () => {
    expect(['bus:0', 'bus:11', 'bus:x', 'a bus:1', 'close > 1'].map(busAt)).toEqual([
      0, 11, -1, -1, -1,
    ]);
  });

  it('names and colours a lane or a bus, and takes them off', () => {
    let look = { ...NO_LOOK, buses: [bus('a', 'b')] };
    look = restyled(look, 'bus:0', { name: 'Entry', color: '#111111' });
    look = restyled(look, 'c', { name: 'Dip' });
    const label = 'as written';
    expect(nameOf(look, { key: 'bus:0', label })).toBe('Entry');
    expect(nameOf(look, { key: 'c', label })).toBe('Dip');
    expect(nameOf(look, { key: 'd', label })).toBe(label);
    // the nearest colour over a lane, its own first
    expect(colorOf(look, { key: 'a', under: ['bus:0'] })).toBe('#111111');
    look = restyled(look, 'g', { color: '#222222' });
    expect(colorOf(look, { key: 'a', under: ['bus:0', 'g'] })).toBe('#222222');
    expect(colorOf(restyled(look, 'a', { color: '#333333' }), { key: 'a', under: ['g'] })).toBe(
      '#333333',
    );
    expect(colorOf(look, { key: 'c', under: [] })).toBeNull();
    expect(restyled(look, 'c', { name: null }).names).toEqual({});
  });

  it('a lane is in one bus, and a bus of one lane is none', () => {
    let look = combined(NO_LOOK, 'a', ['a', 'b']);
    look = combined(look, 'c', ['c', 'd', 'e']);
    expect(lanesOf(look)).toEqual([
      ['a', 'b'],
      ['c', 'd', 'e'],
    ]);
    // 'e' moves to the first; then 'd' too, and the second is none
    look = combined(look, 'bus:0', ['a', 'b', 'e']);
    expect(lanesOf(look)[1]).toEqual(['c', 'd']);
    expect(lanesOf(combined(look, 'bus:0', ['a', 'b', 'e', 'd']))).toEqual([['a', 'b', 'e', 'd']]);
    expect(lanesOf(combined(look, 'bus:1', []))).toEqual([['a', 'b', 'e']]);
  });

  it('keeps the newest hundred rules', () => {
    useLaneLooks.setState({ looks: {} });
    const { setLook } = useLaneLooks.getState();
    const look = { ...NO_LOOK, names: { a: 'A' } };
    for (let k = 0; k <= 100; k++) setLook(`watcher:${String(k)}`, look);
    const rules = Object.keys(useLaneLooks.getState().looks);
    expect([rules.length, rules[0], rules.at(-1)]).toEqual([100, 'watcher:1', 'watcher:100']);
    useLaneLooks.setState({ looks: {} });
  });
});
