import { COVERAGE, MACHINE, machineOf } from '../test/machineBody.ts';
import { fromMachine, withoutState } from './machineDraft.ts';
import { aboutPart, fits, lineOf, partSaid, standingAt } from './machineText.ts';

const draft = fromMachine(MACHINE);
const cover = COVERAGE.states;
const read = machineOf(['a', 'b', 'c', 'd', 'e']); // 0 0 1 1 2
const at = (bar: number, more = {}) => standingAt({ ...read, ...more }, draft, bar, 2);

describe('where a machine stands, in words (LK15)', () => {
  it('counts the bars it has been there and those left to its limit', () => {
    expect(at(1)).toMatchObject({ state: 0, held: '', step: 'No step on this bar.', moved: null });
    expect(at(2)).toMatchObject({
      state: 1,
      held: 'entered now, 20 left',
      step: 'Entered on this bar from Idle, by row 1.',
      moved: '0 0',
    });
    expect(at(3)).toMatchObject({ held: '1 bar, 19 left', step: 'No step on this bar.' });
    expect(at(4)).toMatchObject({ state: 2, moved: '1 0' });
    expect([...at(4).values]).toEqual([
      ['level', '187.40'],
      ['top', '190.00'],
    ]);
  });

  it('says what else moved it, and when its state is not known', () => {
    const [first] = read.steps;
    const step = (cause: number, more = {}) => ({
      at: 4,
      state: 0,
      cause,
      remembered: [],
      ...more,
    });
    const after = (cause: number) => at(4, { states: '00110', steps: [first, step(cause)] });
    expect(after(-2)).toMatchObject({ held: 'entered now', moved: '1 limit' });
    expect(after(-2).step).toBe('Entered on this bar from Breakout, by its time limit.');
    expect(after(-1)).toMatchObject({ moved: 'cancel' });
    expect(after(-1).step).toBe('Entered on this bar from Breakout, by Cancel.');
    // The bars before did not tell the state: no row moved it there.
    const known = at(4, { states: '----2', steps: [step(-3, { state: 2 })] });
    expect(known).toMatchObject({ state: 2, held: 'entered now, 20 left', moved: null });
    expect(known.step).toMatch(/^Known from this bar on/);
    expect(at(1, { states: '-----', steps: [] })).toMatchObject({ state: null, moved: null });
  });
});

describe('a line of the drawing, and it in whole words (LK15)', () => {
  it('has the text at the left and how often it happened at the right', () => {
    const line = (part: string) => lineOf(draft, part, cover, at(4).values);
    expect(line('1')).toMatchObject({ text: 'Breakout', right: '' });
    expect(line('1 0')).toEqual({ lead: '1', text: 'low <= @level', right: '145', never: false });
    expect(line('1 @0')).toMatchObject({ right: '187.40' });
    expect(line('3 limit')).toMatchObject({ text: 'after 5 bars', right: '74' });
    expect(line('cancel')).toMatchObject({ right: '40' });
    expect(lineOf(draft, '1 0', null, undefined).right).toBe('');
    const never = cover.map((c) => ({ ...c, moves: [0] }));
    expect(lineOf(draft, '1 0', never, undefined)).toMatchObject({ right: '0', never: true });
  });

  it('says a part’s text, where it leads and its share of the ways out of its state', () => {
    const about = (part: string) => aboutPart(draft, part, cover);
    expect(about('0')).toBe(
      'Idle: gone back to 161 times, for 23.00 bars at the median and 139 at the most.',
    );
    expect(about('3')).toMatch(/^Continuation: entered 74 times, .* Entering it rings\.$/);
    expect(about('1 0')).toBe(
      'When low <= @level, to Pullback: 145 of the 161 times it left Breakout (90.06%).',
    );
    expect(about('1 limit')).toBe(
      'After 20 bars in Breakout, to Idle: 9 of the 161 times it left Breakout (5.59%).',
    );
    expect(about('1 @0')).toMatch(/^@level = .*, taken on the bar that enters Breakout\.$/);
    expect(about('cancel')).toBe(
      'From any state back to Idle when close < @level * 0.97: 40 times (7 from Breakout, 33 from Pullback).',
    );
    // Not counted, a state that is removed, and no condition yet.
    const less = withoutState(draft, 2);
    expect(aboutPart(less, '1 0', null)).toBe('When low <= @level, to ?.');
    const empty = { ...draft, start: [{ when: ' ', to: 1 }], cancel: '' };
    expect(aboutPart(empty, '0 0', null)).toBe('When its condition holds, to Breakout.');
    expect(aboutPart(empty, 'cancel', cover)).toBe('Nothing cancels it.');
  });
});

describe('what an error or an answer says of the machine that is written (LK15)', () => {
  it.each([
    ['Idle, row 1 is empty', '0 0'],
    ['Breakout, row 2 went to a state that is removed: pick another', '1 1'],
    ['Pullback, its time limit, went to a state that is removed: pick another', '2'],
    ['Continuation: nothing goes to it', '3'],
    ['Cancel: Column 9: there is no @stop', 'cancel when'],
    ['close > (column 8): something is missing', null],
  ])('reads “%s” as %s', (error, part) => {
    expect(partSaid(draft, error)).toBe(part);
  });

  it('knows a state with no name by its number', () => {
    const [first, ...others] = draft.states;
    if (first === undefined) throw new Error('no state');
    const nameless = { ...draft, states: [{ ...first, name: ' ' }, ...others] };
    expect(partSaid(nameless, 'State 1 has no name')).toBe('1');
  });

  it('takes the counts of a machine with the same rows, and no other', () => {
    expect(fits(draft, cover)).toBe(true);
    expect(fits(withoutState(draft, 2), cover)).toBe(false);
    expect(fits({ ...draft, start: [...draft.start, { when: '', to: 1 }] }, cover)).toBe(false);
  });
});
