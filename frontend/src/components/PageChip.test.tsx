import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useUiStore } from '../store/uiStore.ts';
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
    ]);
    expect(screen.getByRole('menuitemradio', { name: 'Watch board' })).toHaveAttribute(
      'aria-checked',
      'true',
    );
    await user.click(screen.getByRole('menuitemradio', { name: 'Portfolio' }));
    expect(useUiStore.getState().view).toBe('portfolio');
    expect(screen.getByRole('button', { name: 'Page: Portfolio' })).toBeInTheDocument();
  });
});
