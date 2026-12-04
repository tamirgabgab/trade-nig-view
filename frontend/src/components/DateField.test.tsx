import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';

import { DateField } from './DateField.tsx';

function Field(props: { min?: string; max?: string; days?: string[]; optional?: boolean }) {
  const [value, setValue] = useState('2024-01-03');
  return (
    <>
      <DateField label="From" value={value} onChange={setValue} {...props} />
      <output>{value}</output>
    </>
  );
}

const input = () => screen.getByRole('textbox', { name: 'From' });
const type = (text: string) => {
  fireEvent.change(input(), { target: { value: text } });
};

describe('DateField', () => {
  it('shows the value as DD/MM/YYYY and takes a typed date when left', () => {
    render(<Field />);
    expect(input()).toHaveValue('03/01/2024');
    type('05/01/2024');
    expect(screen.getByRole('status')).toHaveTextContent('2024-01-03'); // not yet
    fireEvent.blur(input());
    expect(screen.getByRole('status')).toHaveTextContent('2024-01-05');
    expect(input()).toHaveValue('05/01/2024');
  });

  it('says why a date is refused, on Enter, and keeps it until the text is a date it takes', () => {
    render(<Field min="2024-01-01" max="2024-12-31" />);
    type('31/02/2024');
    fireEvent.keyDown(input(), { key: 'Enter' });
    expect(screen.getByRole('alert')).toHaveTextContent('Not a date: type it as DD/MM/YYYY.');
    expect(input()).toHaveAttribute('aria-invalid', 'true');
    type('01/01/2025'); // a date, but out of range: the error stays (UX2)
    expect(screen.getByRole('alert')).toBeInTheDocument();
    fireEvent.blur(input());
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Choose a date from 01/01/2024 to 31/12/2024.',
    );
    expect(input()).toHaveValue('01/01/2025'); // what was typed stays to be fixed
    expect(screen.getByRole('status')).toHaveTextContent('2024-01-03');
    type('05/01/2024');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('undoes the typing on Escape', () => {
    render(<Field />);
    type('07/0');
    fireEvent.keyDown(input(), { key: 'Escape' });
    expect(input()).toHaveValue('03/01/2024');
  });

  it('empties an optional field, and refuses to empty one that is not', () => {
    const { unmount } = render(<Field optional />);
    type('');
    fireEvent.blur(input());
    expect(screen.getByRole('status')).toHaveTextContent(/^$/);
    unmount();
    render(<Field />);
    type('');
    fireEvent.blur(input());
    expect(screen.getByRole('alert')).toBeInTheDocument();
  });

  it('refuses a typed day that its calendar does not offer', () => {
    render(<Field days={['2024-01-02', '2024-01-03', '2024-01-05']} />);
    type('04/01/2024');
    fireEvent.blur(input());
    expect(screen.getByRole('alert')).toHaveTextContent(
      '04/01/2024 is not offered (a weekend or a day with no bars): pick a day on the calendar.',
    );
    expect(screen.getByRole('status')).toHaveTextContent('2024-01-03');
  });

  it('offers only the given days on its calendar and takes a pick', () => {
    render(<Field days={['2024-01-02', '2024-01-03', '2024-01-05']} />);
    fireEvent.click(screen.getByRole('button', { name: 'Choose From on a calendar' }));
    expect(screen.getByRole('button', { name: '04/01/2024' })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: '05/01/2024' }));
    expect(screen.getByRole('status')).toHaveTextContent('2024-01-05');
    expect(input()).toHaveValue('05/01/2024');
  });

  it('offers on its calendar only the given days within min and max', () => {
    render(<Field days={['2024-01-02', '2024-01-03', '2024-01-05']} max="2024-01-04" />);
    fireEvent.click(screen.getByRole('button', { name: 'Choose From on a calendar' }));
    expect(screen.getByRole('button', { name: '03/01/2024' })).toBeEnabled();
    expect(screen.getByRole('button', { name: '05/01/2024' })).toBeDisabled();
  });

  it('opens an empty field on today, not at the end of its range', () => {
    render(<DateField label="From" value="" onChange={() => undefined} optional />);
    fireEvent.click(screen.getByRole('button', { name: 'Choose From on a calendar' }));
    const today = new Date().toISOString().slice(0, 10);
    expect(screen.getByRole('combobox', { name: 'Year' })).toHaveValue(today.slice(0, 4));
  });
});

describe('DateField in a form', () => {
  function Form({ onSubmit }: { onSubmit: (day: string) => void }) {
    const [value, setValue] = useState('2024-01-03');
    return (
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onSubmit(value);
        }}
      >
        <DateField label="From" value={value} onChange={setValue} />
        <button type="submit">Run</button>
      </form>
    );
  }

  it('sends the form with the typed date on Enter', () => {
    const onSubmit = vi.fn();
    render(<Form onSubmit={onSubmit} />);
    type('05/01/2024');
    // jsdom has no implicit submission: the form is sent when Enter is not prevented.
    if (fireEvent.keyDown(input(), { key: 'Enter' }))
      fireEvent.submit(screen.getByRole('button', { name: 'Run' }));
    expect(onSubmit).toHaveBeenCalledWith('2024-01-05');
  });

  it('is not sent while its date is refused', () => {
    const onSubmit = vi.fn();
    render(<Form onSubmit={onSubmit} />);
    type('31/02/2024');
    expect(fireEvent.keyDown(input(), { key: 'Enter' })).toBe(false);
    fireEvent.blur(input());
    fireEvent.submit(screen.getByRole('button', { name: 'Run' }));
    expect(onSubmit).not.toHaveBeenCalled();
    type('05/01/2024');
    fireEvent.blur(input());
    fireEvent.submit(screen.getByRole('button', { name: 'Run' }));
    expect(onSubmit).toHaveBeenCalledWith('2024-01-05');
  });
});
