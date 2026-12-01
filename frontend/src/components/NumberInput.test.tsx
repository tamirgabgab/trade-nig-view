import { fireEvent, render, screen } from '@testing-library/react';

import { groupThousands, splitUnit } from './formatNumber.ts';
import { NumberField } from './NumberField.tsx';
import { NumberInput } from './NumberInput.tsx';

describe('groupThousands', () => {
  it.each([
    ['0', '0'],
    ['999', '999'],
    ['1000', '1,000'],
    ['1000000', '1,000,000'],
    ['-1234567.891', '-1,234,567.891'],
    ['12345.6789', '12,345.6789'],
  ])('%s -> %s', (text, grouped) => {
    expect(groupThousands(text)).toBe(grouped);
  });
});

describe('splitUnit', () => {
  it.each([
    ['Price ₪', ['Price', '₪']],
    ['Risk %', ['Risk', '%']],
    ['Capital $', ['Capital', '$']],
    ['Rent ₪ a month', ['Rent ₪ a month', undefined]],
    ['Years', ['Years', undefined]],
  ])('%s', (label, parts) => {
    expect(splitUnit(label)).toEqual(parts);
  });
});

describe('NumberInput', () => {
  it('shows the grouped number while not edited and the raw one while edited', () => {
    const { container } = render(
      <NumberInput aria-label="Amount" value={1000000} onChange={() => undefined} />,
    );
    const input = screen.getByRole('spinbutton', { name: 'Amount' });
    expect(input).toHaveValue(1000000);
    expect(container).toHaveTextContent('1,000,000');
    expect(input).toHaveAttribute('data-grouped');
    fireEvent.focus(input);
    expect(container).not.toHaveTextContent('1,000,000');
    expect(input).not.toHaveAttribute('data-grouped');
    fireEvent.blur(input);
    expect(container).toHaveTextContent('1,000,000');
  });

  it('adds no layer below a thousand or for an empty field', () => {
    const { container, rerender } = render(
      <NumberInput aria-label="Amount" value={999} onChange={() => undefined} />,
    );
    expect(container.querySelector('[aria-hidden="true"]')).toBeNull();
    rerender(<NumberInput aria-label="Amount" value="" onChange={() => undefined} />);
    expect(container.querySelector('[aria-hidden="true"]')).toBeNull();
  });

  it('shows the plain number when the grouped one does not fit the field', () => {
    const wide = vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockReturnValue(200);
    vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(50);
    const { container, rerender } = render(
      <NumberInput aria-label="Amount" value={1000000} onChange={() => undefined} />,
    );
    const input = screen.getByRole('spinbutton', { name: 'Amount' });
    expect(container).not.toHaveTextContent('1,000,000');
    expect(input).not.toHaveAttribute('data-grouped');
    // A new value that fits is grouped again.
    wide.mockReturnValue(40);
    rerender(<NumberInput aria-label="Amount" value={2000000} onChange={() => undefined} />);
    expect(container).toHaveTextContent('2,000,000');
  });

  it('calls the given focus and blur handlers', () => {
    const [onFocus, onBlur] = [vi.fn(), vi.fn()];
    render(
      <NumberInput
        aria-label="Amount"
        value={5}
        onChange={() => undefined}
        onFocus={onFocus}
        onBlur={onBlur}
      />,
    );
    const input = screen.getByRole('spinbutton');
    fireEvent.focus(input);
    fireEvent.blur(input);
    expect(onFocus).toHaveBeenCalledOnce();
    expect(onBlur).toHaveBeenCalledOnce();
  });
});

describe('NumberField with a unit', () => {
  it('shows the unit inside the field and keeps the whole label as its name', () => {
    render(<NumberField label="Risk %" value={1} min={0} max={100} step={1} onCommit={vi.fn()} />);
    const input = screen.getByRole('spinbutton', { name: 'Risk %' });
    const field = input.closest('label');
    expect(field).toHaveTextContent(/^Risk%$/); // the words, then the unit inside the field
    expect(input.parentElement).toHaveAttribute('data-unit', '%');
  });
});
