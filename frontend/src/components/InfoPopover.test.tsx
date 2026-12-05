import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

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

  it('Esc closes it first: a window listener under it sees the key handled', async () => {
    const user = userEvent.setup();
    const sidebar = vi.fn();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !e.defaultPrevented) sidebar();
    };
    window.addEventListener('keydown', onKey); // like the floating sidebar's, added before
    render(
      <InfoPopover kind="info" label="About it">
        <p>Facts.</p>
      </InfoPopover>,
    );
    const button = screen.getByRole('button', { name: 'About it' });
    await user.click(button);
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(button).toHaveFocus();
    expect(sidebar).not.toHaveBeenCalled();
    await user.keyboard('{Escape}'); // closed: the Esc is the sidebar's again
    expect(sidebar).toHaveBeenCalledOnce();
    window.removeEventListener('keydown', onKey);
  });
});
