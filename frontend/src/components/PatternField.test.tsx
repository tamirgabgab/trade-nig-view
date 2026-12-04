import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';

import { maskClock, parseClock } from './dateText.ts';
import { PatternField } from './PatternField.tsx';

function Time() {
  const [time, setTime] = useState('10:00');
  return (
    <>
      <PatternField
        label="Deposit time"
        optional
        placeholder="HH:MM"
        mask={maskClock}
        parse={(text) => {
          const t = parseClock(text);
          return t === null ? { problem: 'Not a time.' } : { value: t };
        }}
        value={time}
        onChange={setTime}
      />
      <output>{time === '' ? 'none' : time}</output>
      <button
        type="button"
        onClick={() => {
          setTime('08:00');
        }}
      >
        Morning
      </button>
    </>
  );
}

describe('PatternField (UX2)', () => {
  const input = () => screen.getByRole('textbox', { name: 'Deposit time' });

  it('takes a 24-hour time on blur, and an empty one when optional', () => {
    render(<Time />);
    fireEvent.change(input(), { target: { value: '1730' } });
    fireEvent.blur(input());
    expect(screen.getByRole('status')).toHaveTextContent('17:30');
    fireEvent.change(input(), { target: { value: '' } });
    fireEvent.blur(input());
    expect(screen.getByRole('status')).toHaveTextContent('none');
  });

  it('keeps a refused text with its error until it reads', () => {
    render(<Time />);
    fireEvent.change(input(), { target: { value: '25:00' } });
    fireEvent.blur(input());
    expect(input()).toHaveValue('25:00');
    expect(input()).toHaveAccessibleDescription('Not a time.');
    fireEvent.change(input(), { target: { value: '25:0' } });
    expect(screen.getByRole('alert')).toBeInTheDocument();
    fireEvent.change(input(), { target: { value: '23:00' } });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('10:00'); // taken on blur only
  });

  it('clears the error once an optional field is emptied', () => {
    render(<Time />);
    fireEvent.change(input(), { target: { value: '25:00' } });
    fireEvent.blur(input());
    fireEvent.change(input(), { target: { value: '' } });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('drops a refused text when the value is changed from outside', () => {
    render(<Time />);
    fireEvent.change(input(), { target: { value: '25:00' } });
    fireEvent.blur(input());
    fireEvent.click(screen.getByRole('button', { name: 'Morning' }));
    expect(input()).toHaveValue('08:00');
    expect(input()).not.toHaveAttribute('aria-invalid');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });
});
