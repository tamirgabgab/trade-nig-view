import { act, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useHistoryStore } from '../store/historyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { MoreMenu } from './MoreMenu.tsx';

/** Pretend the window is `width` px wide: the max-width queries under it match. */
function stubWidth(width: number) {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({
      matches:
        query.includes('reduce') || width <= Number(/max-width: (\d+)px/.exec(query)?.[1] ?? 0),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  );
}

const items = () =>
  within(screen.getByRole('menu', { name: 'More' }))
    .getAllByRole('menuitem')
    .map((item) => item.textContent);

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
  useHistoryStore.setState({ past: [], future: [] });
  // jsdom has no Fullscreen API.
  Object.defineProperty(document, 'fullscreenElement', { value: null, configurable: true });
});

describe('MoreMenu', () => {
  it('is not there when the bar has room for every button', () => {
    stubWidth(1440);
    render(<MoreMenu />);
    expect(screen.queryByRole('button', { name: 'More' })).toBeNull();
  });

  it('holds what the width leaves out, in order', async () => {
    stubWidth(1280);
    render(<MoreMenu />);
    await userEvent.click(screen.getByRole('button', { name: 'More' }));
    expect(items()).toEqual([
      'UndoCtrl+Z',
      'RedoCtrl+Y',
      'Hide amountsAlt+Shift+M',
      'Switch to light theme',
      'Show keyboard shortcuts?',
      'Demo steps',
      'Copy imageAlt+S',
      'Download PNG',
    ]);
  });

  it('under 1000 px: Compare, Replay, Alert, fullscreen, shortcuts and the layout too', async () => {
    stubWidth(850);
    render(<MoreMenu />);
    await userEvent.click(screen.getByRole('button', { name: 'More' }));
    expect(
      items().map((t) => t.replace(/(Alt|Ctrl)(\+Shift)?\+\w$|\?$|Saved.*$|Loading.*$/, '')),
    ).toEqual([
      'Compare with another symbol',
      'Bar replay',
      'Create alert',
      'Undo',
      'Redo',
      'Hide amounts',
      'Switch to light theme',
      'Show keyboard shortcuts',
      'Demo steps',
      'Enter fullscreen',
      'Copy image',
      'Download PNG',
      'Save layout',
      'Rename…',
      'Make a copy…',
      'Open layout…',
      'Save as default chart',
    ]);
  });

  it('Undo with nothing to undo is disabled; a pick runs and the focus goes back', async () => {
    stubWidth(1000);
    render(<MoreMenu />);
    const more = screen.getByRole('button', { name: 'More' });
    await userEvent.click(more);
    const undo = screen.getByRole('menuitem', { name: /^Undo/ });
    expect(undo).toHaveAttribute('aria-disabled', 'true');
    await userEvent.click(undo);
    expect(screen.getByRole('menu', { name: 'More' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('menuitem', { name: /^Create alert/ }));
    expect(useUiStore.getState().modal).toBe('alert');
    expect(more).toHaveFocus();
  });

  it('closes on a resize, which may hide its button', async () => {
    stubWidth(1280);
    render(<MoreMenu />);
    await userEvent.click(screen.getByRole('button', { name: 'More' }));
    act(() => {
      window.dispatchEvent(new Event('resize'));
    });
    expect(screen.queryByRole('menu', { name: 'More' })).toBeNull();
  });

  it('Esc closes it and gives the focus back to the button', async () => {
    stubWidth(1280);
    render(<MoreMenu />);
    const more = screen.getByRole('button', { name: 'More' });
    await userEvent.click(more);
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('menu', { name: 'More' })).toBeNull();
    expect(more).toHaveFocus();
  });
});
