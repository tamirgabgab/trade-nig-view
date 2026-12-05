import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { InfoPopover } from './InfoPopover.tsx';

describe('InfoPopover (UX8)', () => {
  it('opens a named dialog, and a click outside closes it', async () => {
    const user = userEvent.setup();
    render(
      <>
        <InfoPopover kind="help" label="How it ranks">
          <p>By the median.</p>
        </InfoPopover>
        <p>Outside</p>
      </>,
    );
    const button = screen.getByRole('button', { name: 'How it ranks' });
    expect(button).toHaveAttribute('aria-expanded', 'false');
    await user.click(button);
    expect(button).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByRole('dialog', { name: 'How it ranks' })).toHaveTextContent(
      'By the median.',
    );
    await user.click(screen.getByRole('dialog')); // inside: stays
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    await user.click(screen.getByText('Outside'));
    expect(screen.queryByRole('dialog')).toBeNull();
    await user.click(button);
    await user.click(button); // its button again: closed
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});
