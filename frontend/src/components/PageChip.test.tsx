import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useUiStore, type View } from '../store/uiStore.ts';
import { PageChip } from './PageChip.tsx';

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
});

describe('PageChip (ER4)', () => {
  it('shows only while a rail page is open, and its menu goes to another', async () => {
    const user = userEvent.setup();
    const { rerender } = render(<PageChip />);
    expect(screen.queryByRole('button', { name: /^Page:/ })).toBeNull();
    useUiStore.getState().setView('markets');
    rerender(<PageChip />);
    expect(screen.queryByRole('button', { name: /^Page:/ })).toBeNull();

    useUiStore.getState().setView('board');
    rerender(<PageChip />);
    const chip = screen.getByRole('button', { name: 'Page: Watch board' });
    expect(chip).toHaveTextContent('Watch board');
    await user.click(chip);
    const items = screen.getAllByRole('menuitemradio');
    expect(items.map((i) => i.textContent)).toEqual([
      'Today',
      'Calendar',
      'Screener',
      'Watch board',
      'Portfolio',
      'Wall',
      'Status',
    ]);
    expect(screen.getByRole('menuitemradio', { name: 'Watch board' })).toHaveAttribute(
      'aria-checked',
      'true',
    );
    await user.click(screen.getByRole('menuitemradio', { name: 'Portfolio' }));
    expect(useUiStore.getState().view).toBe('portfolio');
    expect(screen.getByRole('button', { name: 'Page: Portfolio' })).toBeInTheDocument();
  });

  it('works from the keyboard: Enter opens it on the open page, the arrows and Enter go, Esc gives the focus back (ER7)', async () => {
    const user = userEvent.setup();
    useUiStore.getState().setView('board');
    render(<PageChip />);
    await user.tab();
    const chip = screen.getByRole('button', { name: 'Page: Watch board' });
    expect(chip).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(screen.getByRole('menuitemradio', { name: 'Watch board' })).toHaveFocus();
    await user.keyboard('{ArrowDown}{Enter}');
    expect(useUiStore.getState().view).toBe('portfolio');
    expect(screen.queryByRole('menu')).toBeNull();

    await user.keyboard('{Enter}');
    expect(screen.getByRole('menu', { name: 'Pages' })).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('menu')).toBeNull();
    expect(screen.getByRole('button', { name: 'Page: Portfolio' })).toHaveFocus();
  });

  it('a menu left open by a move away (a hotkey, Back) is closed on the next page', async () => {
    const user = userEvent.setup();
    useUiStore.getState().setView('board');
    const { rerender } = render(<PageChip />);
    const go = (...views: View[]) => {
      for (const view of views) {
        act(() => {
          useUiStore.getState().setView(view);
        });
        rerender(<PageChip />);
      }
    };
    // Straight to another page, and by way of the chart.
    for (const [from, ...to] of [
      ['Watch board', 'today'],
      ['Today', 'chart', 'portfolio'],
    ] as const) {
      await user.click(screen.getByRole('button', { name: `Page: ${from}` }));
      expect(screen.getByRole('menu', { name: 'Pages' })).toBeInTheDocument();
      go(...to);
      expect(screen.getByRole('button', { name: /^Page:/ })).toHaveAttribute(
        'aria-expanded',
        'false',
      );
      expect(screen.queryByRole('menu')).toBeNull();
    }
  });
});
