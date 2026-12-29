import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { GENERAL_DEFAULTS } from '../store/generalSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { RailSettings } from './RailSettings.tsx';

const pinned = () => useSettingsStore.getState().general.rail.pinned;

beforeEach(() => {
  useSettingsStore.setState({ general: GENERAL_DEFAULTS });
});

describe('Settings › General › Side panel tabs (UT2)', () => {
  it('pins, unpins and orders the buttons inside their group', async () => {
    const user = userEvent.setup();
    render(<RailSettings />);
    const market = screen.getByRole('group', { name: 'Market' });
    // Pinned first, in their order, then the others.
    expect(
      within(market)
        .getAllByRole('checkbox')
        .map((c) => c.closest('label')?.textContent),
    ).toEqual(['Watchlist', 'Data window', 'Alerts', 'Object tree', 'Scan', 'Desk']);
    expect(screen.getByRole('button', { name: 'Move Watchlist up' })).toHaveAttribute(
      'aria-disabled',
      'true',
    );
    await user.click(screen.getByRole('button', { name: 'Move Alerts up' }));
    expect(pinned().slice(0, 3)).toEqual(['watchlist', 'alerts', 'data']);
    await user.click(within(market).getByRole('checkbox', { name: 'Scan' }));
    expect(pinned()).toContain('scan');
    await user.click(screen.getByRole('checkbox', { name: 'Calendar' }));
    expect(pinned()).not.toContain('calendar');
    // A group with one pinned button has nothing to move.
    expect(screen.queryByRole('button', { name: 'Move Strategy up' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('checkbox', { name: 'Names beside the rail’s icons' }));
    expect(useSettingsStore.getState().general.rail.names).toBe(true);
  });
});
