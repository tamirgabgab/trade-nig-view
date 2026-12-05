import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { useJobStore } from '../store/jobStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { RunStatus } from './RunStatus.tsx';

const run = (here: boolean) => ({
  id: 'planner:compare',
  label: 'Compare',
  pct: 34.6,
  left: 12.2,
  show: () => {
    useUiStore.getState().openPage('planner', 'compare');
  },
  here: () => here,
});

describe('RunStatus (UX6)', () => {
  beforeEach(() => {
    useJobStore.setState({ runs: [] });
    useUiStore.setState({ toast: null, view: 'chart', pageGo: null });
    stubApi({
      '/api/leaderboard/position': () =>
        jsonResponse({ families: [], run: null, running: null, saved: [], sectors: [] }),
      '/api/backfill': () => jsonResponse({ running: false, current: null, rows: [] }),
    });
  });

  it('shows a run with its share done; a click goes to its screen', async () => {
    renderWithQuery(<RunStatus />);
    act(() => {
      useJobStore.getState().track(run(false));
    });
    const chip = screen.getByRole('button', { name: 'Compare 34% done: show it' });
    expect(chip).toHaveAttribute('title', 'About 12 s left: click to see it');
    await userEvent.setup().click(chip);
    expect(useUiStore.getState()).toMatchObject({
      view: 'planner',
      pageGo: { view: 'planner', tab: 'compare' },
    });
  });

  it('says "done" with Show only when its screen is not the one looked at', () => {
    renderWithQuery(<RunStatus />);
    act(() => {
      useJobStore.getState().track(run(true));
      useJobStore.getState().end('planner:compare', 'Compare done');
    });
    expect(useUiStore.getState().toast).toBeNull();
    act(() => {
      useJobStore.getState().track(run(false));
      useJobStore.getState().end('planner:compare', 'Compare done');
    });
    expect(screen.queryByRole('button', { name: /Compare/ })).toBeNull();
    const toast = useUiStore.getState().toast;
    expect(toast?.message).toBe('Compare done');
    act(() => {
      toast?.action?.run();
    });
    expect(useUiStore.getState().view).toBe('planner');
  });
});
