import { fireEvent, render, screen } from '@testing-library/react';

import {
  CURRENCY_DEFAULTS,
  currencySign,
  setAmountsHidden,
  setCurrencySettings,
  groupThousands,
  KIND_WIDEST,
  kindWidth,
  rangeProblem,
  unitRoom,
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
    ['quantity', '1000000000'],
    ['price', '123456.78'],
    ['percent', '-100.25'],
    ['count', '1000000'],
  ])('%s fits %s grouped', (kind, raw) => {
    expect(groupThousands(raw)).toBe(KIND_WIDEST[kind]);
    expect(kindWidth(kind)).toContain(`${String(KIND_WIDEST[kind].length)}ch`);
  });

  it('keeps room for a unit in money and percent fields, and adds it to a field with one', () => {
    expect(kindWidth('money')).toBe('calc(13ch + 32px)');
    expect(kindWidth('percent')).toBe('calc(7ch + 32px)');
    expect(kindWidth('price')).toBe('calc(10ch + 18px)');
    expect(kindWidth('price', '$')).toBe('calc(10ch + 32px)');
  });
});

describe('NumberInput', () => {
  it('marks an amount, and shows no grouped number of it while amounts are hidden (QW5)', () => {
    setAmountsHidden(true);
    const field = (label: string, props: object) => (
      <NumberInput aria-label={label} value={25000} onChange={() => undefined} {...props} />
    );
    const { container } = render(
      <>
        {field('Salary', { kind: 'money' })}
        {field('Capital', { unit: '$' })}
        {field('Limit', { kind: 'price', unit: '$' })}
        {field('Runs', {})}
        <NumberInput aria-label="Empty" kind="money" value="" onChange={() => undefined} />
      </>,
    );
    setAmountsHidden(false);
    const marked = (name: string) =>
      screen.getByRole('spinbutton', { name }).hasAttribute('data-amount');
    expect(['Salary', 'Capital', 'Limit', 'Runs', 'Empty'].map(marked)).toEqual([
      true,
      true,
      false,
      false,
      false,
    ]);
    // The two that are no amount of the user's keep their grouped layer.
    expect(container.querySelectorAll('[data-grouped]')).toHaveLength(2);
  });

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
    const wide = vi.spyOn(Element.prototype, 'scrollWidth', 'get').mockReturnValue(200);
    vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(50);
    const { container, rerender } = render(
      <NumberInput aria-label="Amount" unit="₪" value={1000000} onChange={() => undefined} />,
    );
    const input = screen.getByRole('spinbutton', { name: 'Amount' });
    expect(container).toHaveTextContent('1,000,000');
    expect(input).toHaveAttribute('data-grouped');
    expect(input).toHaveAttribute('title', '1,000,000 ₪');
    expect(container.querySelector('[data-cut]')).toHaveTextContent('1,000,000');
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
  it('shows a given unit inside the field, its name the whole label (UX2: never parsed)', () => {
    render(
      <NumberField
        label="Risk %"
        text="Risk"
        unit="%"
        value={1}
        min={0}
        max={100}
        step={1}
        onCommit={vi.fn()}
      />,
    );
    const input = screen.getByRole('spinbutton', { name: 'Risk %' });
    const field = input.closest('label');
    expect(field).toHaveTextContent(/^Risk%$/); // the words, then the unit inside the field
    expect(input.parentElement).toHaveAttribute('data-unit', '%');
  });

  it('writes a shekel or dollar unit as Settings › Currency says (DEF2)', () => {
    setCurrencySettings({ ...CURRENCY_DEFAULTS, shekel: 'NIS' });
    render(
      <NumberField
        label="Deposit"
        unit="₪"
        value={5}
        min={0}
        max={10}
        step={1}
        onCommit={vi.fn()}
      />,
    );
    setCurrencySettings(CURRENCY_DEFAULTS);
    expect(screen.getByRole('spinbutton', { name: 'Deposit' }).parentElement).toHaveAttribute(
      'data-unit',
      'NIS',
    );
  });
});

describe('rangeProblem (UX2)', () => {
  it.each([
    [5, { min: 0, max: 10 }, null],
    [0, { min: 0, max: 10 }, null], // min is inclusive
    [0, { above: 0, max: 10 }, 'Enter a number above 0, up to 10.'],
    [11, { min: 0, max: 10 }, 'Enter a number from 0 to 10.'],
    [-1, { min: 0, max: 1e15 }, 'Enter a number of 0 or more.'],
    [2e15, { min: 0, max: 1e15 }, 'Enter a number from 0 to 1,000,000,000,000,000.'],
    [-21, { min: -20, max: 1000 }, 'Enter a number from −20 to 1,000.'],
    [Number.NaN, { min: -1e12, max: 1e12 }, 'Enter a number.'],
    [Number.NaN, { above: 1, max: 1e12 }, 'Enter a number above 1.'],
  ] as const)('%s in %o -> %s', (value, bounds, problem) => {
    expect(rangeProblem(value, bounds)).toBe(problem);
  });
});

describe('unitRoom and currencySign (UX2)', () => {
  it('gives a word unit (bps) more room than a sign, and the sign of a currency', () => {
    expect(unitRoom('%')).toBe('22px');
    expect(unitRoom('bps')).toBe('calc(3ch + 14px)');
    expect(kindWidth('count', 'bps')).toBe('calc(9ch + calc(3ch + 14px) + 10px)');
    expect(currencySign('ILS')).toBe('₪');
    expect(currencySign('USD')).toBe('$');
    expect(currencySign('EUR')).toBe('EUR');
  });
});
