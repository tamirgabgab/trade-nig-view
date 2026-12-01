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

  it('says why a date is refused, on Enter, and clears it while typing', () => {
    render(<Field min="2024-01-01" max="2024-12-31" />);
    type('31/02/2024');
    fireEvent.keyDown(input(), { key: 'Enter' });
    expect(screen.getByRole('alert')).toHaveTextContent('Not a date: type it as DD/MM/YYYY.');
    expect(input()).toHaveAttribute('aria-invalid', 'true');
    type('01/01/2025');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    fireEvent.blur(input());
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Choose a date from 01/01/2024 to 31/12/2024.',
    );
    expect(screen.getByRole('status')).toHaveTextContent('2024-01-03');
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
});
