import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import type { FieldOption } from '../components/OperandPicker.tsx';
import { renderWithQuery } from '../test/render.tsx';
import { RuleGroups } from './RuleGroups.tsx';
import { newGroup, toFilters, type Group } from './screenDraft.ts';

const FIELDS: FieldOption[] = [
  { id: 'price', label: 'Price' },
  { id: 'change_pct', label: 'Change %' },
  { id: 'regime', label: 'Regime', names: ['Reversion', 'Random', 'Trend'], first: -1 },
];

let groups: Group[] = [];

function Editor() {
  const [value, setValue] = useState<Group[]>([newGroup()]);
  return (
    <RuleGroups
      groups={value}
      onChange={(next) => {
        groups = next;
        setValue(next);
      }}
      indicators={[]}
      intervals={[]}
      fields={FIELDS}
      own="1D bars"
      interval="1D"
    />
  );
}

const type = async (user: ReturnType<typeof userEvent.setup>, name: string, text: string) => {
  const input = screen.getByRole('spinbutton', { name });
  await user.clear(input);
  await user.type(input, `${text}{Enter}`);
};

describe('The rule editor’s gates and band (LK7)', () => {
  it('asks for at least 2 of 3 rows, and for no more than are left', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Editor />);
    await user.click(screen.getByRole('button', { name: 'Add row' }));
    await user.click(screen.getByRole('button', { name: 'Add row' }));
    const op = screen.getByRole('combobox', { name: 'Group 1 operator' });
    await user.selectOptions(op, 'at_least');
    expect(screen.getByRole('spinbutton', { name: 'Group 1 at least' })).toHaveValue(2);
    expect(screen.getByRole('group', { name: 'Group 1' })).toHaveTextContent('of 3');
    await type(user, 'Group 1 at least', '3');
    expect(groups[0]).toMatchObject({ op: 'at_least', k: 3 });
    await user.click(screen.getByRole('button', { name: 'Remove Row 1.3' }));
    expect(groups[0]).toMatchObject({ op: 'at_least', k: 2 });
    await user.selectOptions(op, 'and');
    expect(screen.queryByRole('spinbutton', { name: 'Group 1 at least' })).toBeNull();
    expect(toFilters(groups).groups?.[0]).not.toHaveProperty('k');
  });

  it('gives a score group’s rows weights and says the most they reach', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Editor />);
    await user.click(screen.getByRole('button', { name: 'Add row' }));
    expect(screen.queryByRole('spinbutton', { name: 'Row 1.1: weight' })).toBeNull();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Group 1 operator' }), 'score');
    await type(user, 'Row 1.1: weight', '2.5');
    await type(user, 'Group 1 score', '3');
    expect(screen.getByRole('group', { name: 'Group 1' })).toHaveTextContent('of 3.50');
    expect(toFilters(groups).groups?.[0]).toMatchObject({
      op: 'score',
      threshold: 3,
      rows: [{ weight: 2.5 }, {}],
    });
  });

  it('holds a row until the other side of a band, on the side its operator needs', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Editor />);
    const row = within(screen.getByRole('group', { name: 'Row 1.1' }));
    await user.selectOptions(row.getByRole('combobox', { name: 'Row 1.1: operator' }), 'lt');
    await type(user, 'Value', '30');
    // unticked, it names no sign: there is no second number yet
    expect(row.getByText(/^stays true until/)).toHaveTextContent(/^stays true until…$/);
    await user.click(row.getByRole('checkbox', { name: 'Row 1.1: stays true until' }));
    expect(row.getByRole('spinbutton', { name: 'Row 1.1: until value' })).toHaveValue(33);
    expect(row.getByText(/^stays true until/)).toHaveTextContent(/^stays true until >$/);
    await type(user, 'Row 1.1: until value', '35');
    expect(groups[0]?.rows[0]).toMatchObject({ op: 'lt', until: 35 });
    // the other operator starts without a band: 35 is on its wrong side
    await user.selectOptions(row.getByRole('combobox', { name: 'Row 1.1: operator' }), 'gt');
    expect(groups[0]?.rows[0]?.until).toBeUndefined();
    await user.click(row.getByRole('checkbox', { name: 'Row 1.1: stays true until' }));
    expect(groups[0]?.rows[0]?.until).toBe(27);
    // a cross has no band to hold
    await user.selectOptions(
      row.getByRole('combobox', { name: 'Row 1.1: operator' }),
      'crosses_above',
    );
    expect(row.queryByRole('checkbox', { name: 'Row 1.1: stays true until' })).toBeNull();
  });

  it('keeps the remove button last, out of the block the fields wrap in (FL1)', () => {
    renderWithQuery(<Editor />);
    const row = screen.getByRole('group', { name: 'Row 1.1' });
    expect(row.children).toHaveLength(2);
    expect(row.firstElementChild).toContainElement(
      screen.getByRole('checkbox', { name: 'Row 1.1: stays true until' }),
    );
    expect(row.lastElementChild).toBe(screen.getByRole('button', { name: 'Remove Row 1.1' }));
  });

  it('never leaves a band on the wrong side of the number', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Editor />);
    const row = within(screen.getByRole('group', { name: 'Row 1.1' }));
    const op = row.getByRole('combobox', { name: 'Row 1.1: operator' });
    await user.selectOptions(op, 'lt');
    await type(user, 'Value', '30');
    await user.click(row.getByRole('checkbox', { name: 'Row 1.1: stays true until' }));
    // a number under the band's edge keeps it, one past it moves it
    await type(user, 'Value', '31');
    expect(groups[0]?.rows[0]?.until).toBe(33);
    await type(user, 'Value', '40');
    expect(groups[0]?.rows[0]?.until).toBe(44);
    // through a set of values, the other operator starts without one
    await user.selectOptions(op, 'in');
    await user.selectOptions(op, 'gt');
    expect(groups[0]?.rows[0]).toMatchObject({ op: 'gt', right: { kind: 'value' } });
    expect(groups[0]?.rows[0]?.until).toBeUndefined();
  });

  it('keeps a row’s weight when its left side becomes a named field', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Editor />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Group 1 operator' }), 'score');
    await type(user, 'Row 1.1: weight', '2.5');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Row 1.1: left' }), 'Regime');
    expect(groups[0]?.rows[0]).toMatchObject({ op: 'eq', weight: 2.5 });
  });
});
