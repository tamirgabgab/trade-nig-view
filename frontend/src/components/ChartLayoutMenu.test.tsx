import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useWorkspaceStore } from '../store/workspaceStore.ts';
import { ChartLayoutMenu } from './ChartLayoutMenu.tsx';

beforeEach(() => {
  localStorage.clear();
  useChartStore.setState(useChartStore.getInitialState());
  useReplayStore.setState(useReplayStore.getInitialState());
  useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
});

describe('ChartLayoutMenu', () => {
  it('lists the grids as radio items and the syncs as checkboxes', async () => {
    const user = userEvent.setup();
    render(<ChartLayoutMenu />);
    await user.click(screen.getByRole('button', { name: 'Chart grid: One chart' }));

    expect(screen.getAllByRole('menuitemradio').map((item) => item.textContent)).toEqual([
      'One chart',
      'Two charts side by side',
      'Two charts stacked',
      'Four charts',
    ]);
    expect(screen.getByRole('menuitemradio', { name: 'One chart' })).toHaveFocus();
    const syncs = screen.getAllByRole('menuitemcheckbox');
    expect(syncs.map((item) => [item.textContent, item.getAttribute('aria-checked')])).toEqual([
      ['Sync symbol', 'false'],
      ['Sync interval', 'false'],
      ['Sync crosshair', 'true'],
      ['Sync time range', 'true'],
    ]);
  });

  it('picks a grid and turns a sync on', async () => {
    const user = userEvent.setup();
    render(<ChartLayoutMenu />);
    await user.click(screen.getByRole('button', { name: /^Chart grid/ }));
    await user.click(screen.getByRole('menuitemradio', { name: 'Four charts' }));
    expect(useWorkspaceStore.getState().grid).toBe('2x2');
    expect(screen.getByRole('button', { name: 'Chart grid: Four charts' })).toHaveFocus();

    await user.click(screen.getByRole('button', { name: /^Chart grid/ }));
    await user.click(screen.getByRole('menuitemcheckbox', { name: 'Sync symbol' }));
    expect(useWorkspaceStore.getState().sync.symbol).toBe(true);
  });

  it('keeps the grid during a replay', async () => {
    useReplayStore.setState({ mode: 'on' });
    const user = userEvent.setup();
    render(<ChartLayoutMenu />);
    await user.click(screen.getByRole('button', { name: /^Chart grid/ }));
    const four = screen.getByRole('menuitemradio', { name: /Four charts/ });
    expect(four).toHaveTextContent('after the replay');
    await user.click(four);
    expect(useWorkspaceStore.getState().grid).toBe('1x1');
  });
});
