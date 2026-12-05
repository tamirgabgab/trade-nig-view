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

  it('keeps an out-of-range text with its error until it is fixed, never a typed prefix', async () => {
    const user = userEvent.setup();
    const seen: number[] = [];
    render(<Field onValue={(v) => seen.push(v)} />);
    const input = screen.getByRole('spinbutton', { name: 'Commission' });
    await user.clear(input);
    await user.type(input, '250'); // 2 and 25 are in range, 250 is not
    expect(seen.at(-1)).toBe(5); // the value from before the edit, not 25
    expect(screen.queryByRole('alert')).not.toBeInTheDocument(); // not while typing
    await user.tab();
    expect(input).toHaveValue(250); // the text stays to be fixed (UX2)
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByRole('alert')).toHaveTextContent('Enter a number from 0 to 100.');
    expect(input).toHaveAccessibleDescription('Enter a number from 0 to 100.');
    await user.type(input, '{Backspace}');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument(); // gone once it fits
    expect(seen.at(-1)).toBe(25);
  });

  it('refuses a fraction in a count field (the endpoints take whole numbers)', async () => {
    const user = userEvent.setup();
    const seen: number[] = [];
    render(
      <PlannerNumber
        label="Grants"
        kind="count"
        value={5}
        max={20}
        onChange={(v) => seen.push(v)}
      />,
    );
    const input = screen.getByRole('spinbutton', { name: 'Grants' });
    await user.clear(input);
    await user.type(input, '2.5');
    await user.tab();
    expect(seen.at(-1)).toBe(5); // the value from before the edit, not the prefix 2
    expect(screen.getByRole('alert')).toHaveTextContent('Enter a whole number.');
  });

  it('brings the value back on Escape', async () => {
    const user = userEvent.setup();
    const seen: number[] = [];
    render(<Field onValue={(v) => seen.push(v)} />);
    const input = screen.getByRole('spinbutton', { name: 'Commission' });
    await user.clear(input);
    await user.tab();
    expect(screen.getByRole('alert')).toBeInTheDocument();
    await user.click(input);
    await user.keyboard('{Escape}');
    expect(input).toHaveValue(5);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('drops a refused text when the value changes from outside (the other option)', async () => {
    const user = userEvent.setup();
    const field = (value: number) => (
      <PlannerNumber label="Commission" value={value} max={100} onChange={() => undefined} />
    );
    const { rerender } = render(field(5));
    const input = screen.getByRole('spinbutton', { name: 'Commission' });
    await user.clear(input);
    await user.type(input, '250');
    await user.tab();
    expect(screen.getByRole('alert')).toBeInTheDocument();
    rerender(field(7));
    expect(input).toHaveValue(7);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('holds its form while it shows a refused value', async () => {
    const user = userEvent.setup();
    const submit = vi.fn((e: { preventDefault: () => void }) => {
      e.preventDefault();
    });
    render(
      <form onSubmit={submit}>
        <Field onValue={() => undefined} />
        <button type="submit">Run</button>
      </form>,
    );
    const input = screen.getByRole('spinbutton', { name: 'Commission' });
    await user.clear(input);
    await user.type(input, '250');
    await user.click(screen.getByRole('button', { name: 'Run' }));
    expect(submit).not.toHaveBeenCalled();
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
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Enter a number from 0 to 1,000,000,000,000,000.',
    );
    expect(input).toHaveAttribute('max', String(LARGEST));
  });
});
