import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { useUiStore } from '../store/uiStore.ts';
import { SkipLinks } from './SkipLinks.tsx';

describe('SkipLinks (UX9)', () => {
  beforeEach(() => {
    useUiStore.setState({ view: 'chart' });
  });

  it('goes to the chart, and to the side panel or else the rail', async () => {
    const user = userEvent.setup();
    const { rerender } = render(
      <>
        <SkipLinks />
        <main id="chart-main" aria-label="Chart" />
        <div id="sidebar-rail">
          <button type="button" tabIndex={0}>
            Show watchlist
          </button>
        </div>
      </>,
    );
    await user.click(screen.getByRole('button', { name: 'Skip to content' }));
    expect(screen.getByRole('main', { name: 'Chart' })).toHaveFocus();
    await user.click(screen.getByRole('button', { name: 'Skip to the side panel' }));
    expect(screen.getByRole('button', { name: 'Show watchlist' })).toHaveFocus();
    rerender(
      <>
        <SkipLinks />
        <section id="side-panel" aria-label="Watchlist" />
      </>,
    );
    await user.click(screen.getByRole('button', { name: 'Skip to the side panel' }));
    expect(screen.getByRole('region', { name: 'Watchlist' })).toHaveFocus();
  });

  it('on a page: to its title; no side panel link', () => {
    useUiStore.setState({ view: 'agents' });
    render(<SkipLinks />);
    expect(screen.queryByRole('button', { name: 'Skip to the side panel' })).toBeNull();
  });
});
