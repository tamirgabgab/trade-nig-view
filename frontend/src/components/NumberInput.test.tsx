import { fireEvent, render, screen } from '@testing-library/react';

import {
  groupThousands,
  KIND_WIDEST,
  kindWidth,
  priceField,
  splitUnit,
  type NumberKind,
} from './formatNumber.ts';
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

describe('kindWidth (UX1)', () => {
  it.each<[NumberKind, string]>([
    ['money', '1000000000'],
    ['price', '123456.78'],
    ['percent', '-100.25'],
    ['count', '1000000'],
  ])('%s fits %s grouped', (kind, raw) => {
    expect(groupThousands(raw)).toBe(KIND_WIDEST[kind]);
    expect(kindWidth(kind, false)).toContain(`${String(KIND_WIDEST[kind].length)}ch`);
  });

  it('keeps room for a unit in money and percent fields, and adds it to a field with one', () => {
    expect(kindWidth('money', false)).toBe('calc(13ch + 32px)');
    expect(kindWidth('percent', false)).toBe('calc(7ch + 32px)');
    expect(kindWidth('price', false)).toBe('calc(10ch + 18px)');
    expect(kindWidth('price', true)).toBe('calc(10ch + 32px)');
  });
});

describe('priceField (F-3)', () => {
  it.each([
    [22.422522013, 2, '22.42'],
    [1.23456, 4, '1.2346'],
    [100, 2, '100.00'],
    [7.4, 0, '7'],
  ])('%s at %s decimals -> %s', (value, decimals, text) => {
    expect(priceField(value, decimals)).toBe(text);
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

  it('keeps the grouped number when it does not fit, with the whole value as its title (UX1)', () => {
    const wide = vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockReturnValue(200);
    vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(50);
    const { container, rerender } = render(
      <NumberInput aria-label="Amount" unit="₪" value={1000000} onChange={() => undefined} />,
    );
    const input = screen.getByRole('spinbutton', { name: 'Amount' });
    expect(container).toHaveTextContent('1,000,000');
    expect(input).toHaveAttribute('data-grouped');
    expect(input).toHaveAttribute('title', '1,000,000 ₪');
    // A new value that fits has no title.
    wide.mockReturnValue(40);
    rerender(
      <NumberInput aria-label="Amount" unit="₪" value={2000000} onChange={() => undefined} />,
    );
    expect(container).toHaveTextContent('2,000,000');
    expect(input).not.toHaveAttribute('title');
  });

  it('is as wide as its kind needs, with room for a unit (UX1)', () => {
    const { container } = render(
      <>
        <NumberInput aria-label="Capital" kind="money" value={1} onChange={() => undefined} />
        <NumberInput aria-label="Bars" value={1} onChange={() => undefined} />
      </>,
    );
    const [money, count] = container.querySelectorAll<HTMLElement>('[data-kind]');
    expect(money?.dataset['kind']).toBe('money');
    expect(money?.style.getPropertyValue('--number-width')).toBe('calc(13ch + 32px)');
    expect(count?.dataset['kind']).toBe('count');
    expect(count?.style.getPropertyValue('--number-width')).toBe('calc(9ch + 18px)');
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
