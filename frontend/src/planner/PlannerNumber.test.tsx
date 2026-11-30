import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import { LARGEST, PlannerNumber } from './PlannerNumber.tsx';

function Field({ onValue }: { onValue: (value: number) => void }) {
  const [value, setValue] = useState(5);
  return (
    <PlannerNumber
      label="Commission"
      value={value}
      max={100}
      onChange={(next) => {
        setValue(next);
        onValue(next);
      }}
    />
  );
}

describe('PlannerNumber', () => {
  it('applies a typed number in range at once', async () => {
    const user = userEvent.setup();
    const seen: number[] = [];
    render(<Field onValue={(v) => seen.push(v)} />);
    const input = screen.getByRole('spinbutton', { name: 'Commission' });
    await user.clear(input);
    await user.type(input, '25');
    expect(seen.at(-1)).toBe(25);
    await user.tab();
    expect(input).toHaveValue(25);
  });

  it('restores the value from before the edit when the text left behind is out of range', async () => {
    const user = userEvent.setup();
    const seen: number[] = [];
    render(<Field onValue={(v) => seen.push(v)} />);
    const input = screen.getByRole('spinbutton', { name: 'Commission' });
    await user.clear(input);
    await user.type(input, '250'); // 2 and 25 are in range, 250 is not
    await user.tab();
    expect(seen.at(-1)).toBe(5);
    expect(input).toHaveValue(5);
    // The same for a field left empty.
    await user.clear(input);
    await user.tab();
    expect(input).toHaveValue(5);
  });

  it('keeps every number within what the backend takes (±1e15) when no max is given', async () => {
    // A scenario holding 2e15 was refused on every planner call and autosave (V4 review).
    const user = userEvent.setup();
    const seen: number[] = [];
    render(<PlannerNumber label="Commission" value={5} onChange={(v) => seen.push(v)} />);
    const input = screen.getByRole('spinbutton', { name: 'Commission' });
    await user.clear(input);
    await user.type(input, '2000000000000000');
    await user.tab();
    expect(seen.at(-1)).toBe(5);
    expect(input).toHaveAttribute('max', String(LARGEST));
  });
});
