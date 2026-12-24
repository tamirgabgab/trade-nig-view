import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { ShortcutsDialog } from './ShortcutsDialog.tsx';
import { opensShortcuts } from './keyTarget.ts';
import { useAppHotkeys } from './useAppHotkeys.ts';

function Harness() {
  useAppHotkeys();
  return (
    <>
      <input aria-label="Field" />
      <button type="button">Chart</button>
      <ShortcutsDialog />
    </>
  );
}

afterEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
});

describe('ShortcutsDialog', () => {
  it('opens with ?, lists the shortcuts, closes with Esc and gives focus back', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Harness />);
    const chart = screen.getByRole('button', { name: 'Chart' });
    chart.focus();

    await user.keyboard('?');
    const dialog = screen.getByRole('dialog', { name: 'Keyboard shortcuts' });
    expect(dialog).toHaveTextContent('Add an indicator');
    expect(dialog).toHaveTextContent('Trend line');
    expect(dialog).toHaveTextContent('Ctrl+Shift+Z');
    expect(dialog).toHaveTextContent('On a Mac, Cmd stands for Ctrl.');
    expect(screen.getByRole('button', { name: 'Close' })).toHaveFocus();
    // While it is open, typing does not stack a symbol search on top.
    await user.keyboard('a');
    expect(useUiStore.getState().modal).toBe('shortcuts');

    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(chart).toHaveFocus();
  });

  it('Alt+Shift+M hides the amounts everywhere: in a field, a dialog and an open calendar (QW5)', async () => {
    const user = userEvent.setup();
    const hidden = () => useSettingsStore.getState().privacy.hide_amounts;
    renderWithQuery(<Harness />);
    screen.getByRole('textbox', { name: 'Field' }).focus();
    await user.keyboard('{Alt>}{Shift>}[KeyM]{/Shift}{/Alt}');
    expect(hidden()).toBe(true);
    act(() => {
      useUiStore.getState().openModal('shortcuts');
    });
    await user.keyboard('{Alt>}{Shift>}[KeyM]{/Shift}{/Alt}');
    expect(hidden()).toBe(false);
    // A widget that keeps the letters typed in it.
    screen.getByRole('dialog').addEventListener('keydown', (event) => {
      event.stopPropagation();
    });
    await user.keyboard('{Alt>}{Shift>}[KeyM]{/Shift}{/Alt}');
    expect(hidden()).toBe(true);
    useSettingsStore.setState(useSettingsStore.getInitialState());
  });

  it('ignores ? typed in a text field or with a modifier', () => {
    const input = document.createElement('input');
    const key = (init: KeyboardEventInit, target: EventTarget = document.body) => {
      const event = new KeyboardEvent('keydown', { key: '?', ...init });
      Object.defineProperty(event, 'target', { value: target });
      return opensShortcuts(event);
    };
    expect(key({})).toBe(true);
    expect(key({}, input)).toBe(false);
    expect(key({ ctrlKey: true })).toBe(false);
  });

  it('lets the keyboard scroll its list (V6-13)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Harness />);
    await user.keyboard('?');
    const list = await screen.findByRole('region', { name: 'Shortcut list' });
    expect(list).toHaveAttribute('tabindex', '0');
  });
});
