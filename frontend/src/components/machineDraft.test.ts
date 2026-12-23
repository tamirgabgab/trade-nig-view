import {
  fromMachine,
  IDLE,
  namesOf,
  newMachine,
  toMachine,
  withoutState,
  withState,
} from './machineDraft.ts';
import templates from './machineTemplates.json';

describe('the draft of a state machine (LK14)', () => {
  it.each(templates)('sends $id back as it was read', async ({ machine }) => {
    expect(await toMachine(fromMachine(machine), '1D')).toEqual(machine);
  });

  it('keeps the rows on a state that is renamed, and says which lost the one removed', async () => {
    const draft = fromMachine(templates[0]?.machine as never);
    const [first, second] = draft.states;
    if (first === undefined || second === undefined) throw new Error('no states');
    // While it is typed, a name may be another state's.
    const renamed = { ...draft, states: draft.states.map((s) => ({ ...s, name: 'Same' })) };
    expect((await toMachine(renamed, '1D')).start[0]?.to).toBe('Same');
    expect(renamed.states[0]?.moves[0]?.to).toBe(second.id);

    const without = withoutState(draft, second.id);
    expect(without.states.map((s) => s.name)).toEqual(['Breakout', 'Continuation']);
    await expect(toMachine(without, '1D')).rejects.toThrow(
      'Breakout, row 1 went to a state that is removed: pick another',
    );
    const again = withState(without);
    expect(again.states.at(-1)).toMatchObject({ name: 'State 4', after: IDLE, limit: 20 });
  });

  it('says which field is empty', async () => {
    const draft = newMachine();
    await expect(toMachine(draft, '1D')).rejects.toThrow('Idle, row 1 is empty');
    const started = { ...draft, start: [{ when: 'close > open', to: 1 }] };
    expect((await toMachine(started, '1D')).cancel).toBeNull();
    const nameless = { ...started, states: started.states.map((s) => ({ ...s, name: ' ' })) };
    await expect(toMachine(nameless, '1D')).rejects.toThrow('State 1 has no name');
  });

  it('names what the conditions may read: the automatic ones, then the states’', () => {
    expect(namesOf(fromMachine(templates[0]?.machine as never))).toEqual([
      'entry_close',
      'entry_high',
      'entry_low',
      'high_since',
      'low_since',
      'level',
      'top',
    ]);
  });
});
