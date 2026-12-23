import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useRef } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { useRovingToolbar } from './useRovingToolbar.ts';

function Bar({ onMenu }: { onMenu: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useRovingToolbar(ref);
  return (
    <>
      <button type="button">Before</button>
      <div ref={ref} role="toolbar" aria-orientation="vertical" aria-label="Tools">
        <button type="button">Cursor</button>
        <div>
          <button type="button">Lines</button>
          <button type="button" data-more="" aria-haspopup="menu" onClick={onMenu}>
            Lines: all tools
          </button>
        </div>
        <button type="button" data-soon="" tabIndex={-1}>
          Later
        </button>
        <button type="button">Eraser</button>
      </div>
      <button type="button">After</button>
    </>
  );
}

describe('useRovingToolbar (UX9)', () => {
  it('is one Tab stop; ↑/↓, Home/End move; → opens the group menu', async () => {
    const user = userEvent.setup();
    const onMenu = vi.fn();
    render(<Bar onMenu={onMenu} />);
    const button = (name: string) => screen.getByRole('button', { name });
    await user.tab();
    await user.tab();
    expect(button('Cursor')).toHaveFocus();
    await user.tab();
    expect(button('After')).toHaveFocus();
    await user.tab({ shift: true });
    expect(button('Cursor')).toHaveFocus();
    // A button with no group of its own opens no menu.
    await user.keyboard('{ArrowRight}');
    expect(onMenu).not.toHaveBeenCalled();
    await user.keyboard('{ArrowDown}');
    expect(button('Lines')).toHaveFocus();
    await user.keyboard('{ArrowRight}');
    expect(onMenu).toHaveBeenCalledTimes(1);
    await user.keyboard('{ArrowDown}');
    // Past the group's arrow and a later round's button.
    expect(button('Eraser')).toHaveFocus();
    await user.keyboard('{ArrowDown}');
    expect(button('Cursor')).toHaveFocus();
    await user.keyboard('{End}');
    expect(button('Eraser')).toHaveFocus();
    // The stop stays on the button focused last.
    await user.tab();
    await user.tab({ shift: true });
    expect(button('Eraser')).toHaveFocus();
    await user.keyboard('{Home}');
    expect(button('Cursor')).toHaveFocus();
  });

  it.each(['Alt', 'Control', 'Shift', 'Meta'])(
    'leaves a key with %s held to the shortcuts (Alt+↓ is the watchlist’s next, FL1)',
    async (held) => {
      const user = userEvent.setup();
      const onMenu = vi.fn();
      render(<Bar onMenu={onMenu} />);
      const lines = screen.getByRole('button', { name: 'Lines' });
      lines.focus();
      await user.keyboard(`{${held}>}{ArrowDown}{ArrowUp}{Home}{End}{ArrowRight}{/${held}}`);
      expect(lines).toHaveFocus();
      expect(onMenu).not.toHaveBeenCalled();
    },
  );
});
