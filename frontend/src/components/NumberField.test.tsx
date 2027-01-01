import { fireEvent, render, screen } from '@testing-library/react';

import { NumberField } from './NumberField.tsx';

describe('NumberField', () => {
  it('keeps the typed text and commits a valid number on Enter or blur only', () => {
    const commit = vi.fn();
    render(
      <NumberField
        label="Risk %"
        text="Risk"
        unit="%"
        value={1}
        above={0}
        max={100}
        step={0.25}
        onCommit={commit}
      />,
    );
    const input = screen.getByRole('spinbutton', { name: 'Risk %' });
    fireEvent.change(input, { target: { value: '0' } });
    expect(input).toHaveValue(0); // not snapped back while typing
    expect(screen.queryByRole('alert')).not.toBeInTheDocument(); // nor said while typing
    fireEvent.change(input, { target: { value: '0.5' } });
    fireEvent.keyDown(input, { key: 'Enter' });
    expect(commit).toHaveBeenCalledWith(0.5);
  });

  it('keeps a refused value with its error under the field until it is fixed (UX2)', () => {
    const commit = vi.fn();
    render(<NumberField label="Risk" value={1} above={0} max={100} step={1} onCommit={commit} />);
    const input = screen.getByRole('spinbutton', { name: 'Risk' });
    fireEvent.change(input, { target: { value: '0' } });
    fireEvent.blur(input);
    expect(commit).not.toHaveBeenCalled(); // 0 is out of (0, 100]
    expect(input).toHaveValue(0); // no silent revert
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(input).toHaveAccessibleDescription('Enter a number above 0, up to 100.');
    fireEvent.change(input, { target: { value: '-1' } });
    expect(screen.getByRole('alert')).toBeInTheDocument(); // still wrong: still said
    fireEvent.change(input, { target: { value: '2' } });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument(); // fits: gone at once
    fireEvent.blur(input);
    expect(commit).toHaveBeenCalledWith(2);
  });

  it('takes its min inclusive, as PlannerNumber does', () => {
    const commit = vi.fn();
    render(<NumberField label="Cost" value={1} min={0} max={5} step={1} onCommit={commit} />);
    const input = screen.getByRole('spinbutton', { name: 'Cost' });
    fireEvent.change(input, { target: { value: '0' } });
    fireEvent.blur(input);
    expect(commit).toHaveBeenCalledWith(0);
    fireEvent.change(input, { target: { value: '6' } });
    fireEvent.blur(input);
    expect(screen.getByRole('alert')).toHaveTextContent('Enter a number from 0 to 5.');
  });

  it('says half a number typed in an empty field, which no change tells of', () => {
    const clear = vi.fn();
    const commit = vi.fn();
    render(
      <NumberField label="R" value={null} max={9} step={1} onClear={clear} onCommit={commit} />,
    );
    const input = screen.getByRole('spinbutton', { name: 'R' });
    const half = vi.spyOn(input as HTMLInputElement, 'validity', 'get');
    half.mockReturnValue({ badInput: true } as ValidityState);
    fireEvent.blur(input);
    expect(screen.getByRole('alert')).toBeInTheDocument();
    half.mockRestore(); // deleted again: no change tells of that either
    fireEvent.blur(input);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(clear).not.toHaveBeenCalled();
    expect(commit).not.toHaveBeenCalled();
  });

  it('drops a refused value when the stored one changes from outside', () => {
    const field = (value: number) => (
      <NumberField label="Cost" value={value} min={0} max={5} step={1} onCommit={vi.fn()} />
    );
    const { rerender } = render(field(1));
    const input = screen.getByRole('spinbutton', { name: 'Cost' });
    fireEvent.change(input, { target: { value: '9' } });
    fireEvent.blur(input);
    rerender(field(3)); // another profile's, a board loaded
    expect(input).toHaveValue(3);
    expect(input).not.toHaveAttribute('data-refused');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('brings the stored value back on Escape', () => {
    render(<NumberField label="Cost" value={1} min={0} max={5} step={1} onCommit={vi.fn()} />);
    const input = screen.getByRole('spinbutton', { name: 'Cost' });
    fireEvent.change(input, { target: { value: '9' } });
    fireEvent.blur(input);
    fireEvent.keyDown(input, { key: 'Escape' });
    expect(input).toHaveValue(1);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('puts its label above the field, or beside it in a toolbar', () => {
    const { container } = render(
      <>
        <NumberField label="A" value={1} min={0} max={5} step={1} onCommit={vi.fn()} />
        <NumberField inline label="B" value={1} min={0} max={5} step={1} onCommit={vi.fn()} />
      </>,
    );
    const [above, beside] = container.querySelectorAll('label');
    expect(above?.className).not.toMatch(/inline/);
    expect(beside?.className).toMatch(/inline/);
  });
});
