import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import { RootErrorBoundary } from './RootErrorBoundary.tsx';

let broken = true;

function Fragile() {
  if (broken) throw new Error('boom');
  return <p>The app</p>;
}

describe('RootErrorBoundary (UX5)', () => {
  it('shows an error screen with Try again instead of a blank page, and recovers', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    broken = true;
    render(
      <RootErrorBoundary>
        <Fragile />
      </RootErrorBoundary>,
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong on this screen');
    expect(screen.getByText('boom')).toBeInTheDocument();
    broken = false;
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(screen.getByText('The app')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('renders its children when nothing fails', () => {
    function Fine() {
      const [text] = useState('Fine');
      return <p>{text}</p>;
    }
    render(
      <RootErrorBoundary>
        <Fine />
      </RootErrorBoundary>,
    );
    expect(screen.getByText('Fine')).toBeInTheDocument();
  });
});
