import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubFetchJson } from '../test/render.tsx';
import { TopToolbar } from './TopToolbar.tsx';

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
  stubFetchJson(200, { symbols: [] });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const CHART_ONLY = [
  /^Symbol search/,
  'Compare with another symbol',
  /^Chart type/,
  'Indicators',
  'Structure',
  'Alert',
  'Replay',
  'Undo',
  'Redo',
  /^Layout:/,
  'Take a snapshot',
];
const EVERY_VIEW = [
  'Switch to light theme',
  'Show keyboard shortcuts',
  'Open chart settings',
  /^(Enter|Exit) fullscreen$/,
];

describe('TopToolbar', () => {
  it('switches views; the open one is current, Markets waits for G5', async () => {
    const user = userEvent.setup();
    renderWithQuery(<TopToolbar />);
    const views = screen.getByRole('navigation', { name: 'Views' });
    const button = (name: string) => within(views).getByRole('button', { name });
    expect(button('Chart')).toHaveAttribute('aria-current', 'page');

    await user.click(button('Research'));
    expect(useUiStore.getState().view).toBe('research');
    expect(button('Research')).toHaveAttribute('aria-current', 'page');
    expect(button('Chart')).not.toHaveAttribute('aria-current');

    // The current view again stays where it is (no toggle back, as the old Research button did).
    await user.click(button('Research'));
    expect(useUiStore.getState().view).toBe('research');

    expect(button('Markets')).toHaveAttribute('aria-disabled', 'true');
    await user.click(button('Markets'));
    expect(useUiStore.getState().view).toBe('research');

    await user.click(button('Planner'));
    expect(useUiStore.getState().view).toBe('planner');
    await user.click(button('Chart'));
    expect(useUiStore.getState().view).toBe('chart');
  });

  it("shows the chart's controls on the chart only", async () => {
    const user = userEvent.setup();
    renderWithQuery(<TopToolbar />);
    const bar = screen.getByRole('toolbar', { name: 'Chart toolbar' });
    for (const name of [...CHART_ONLY, ...EVERY_VIEW]) {
      expect(within(bar).getByRole('button', { name })).toBeInTheDocument();
    }
    for (const view of ['Research', 'Planner']) {
      await user.click(within(bar).getByRole('button', { name: view }));
      for (const name of CHART_ONLY) {
        expect(within(bar).queryByRole('button', { name })).not.toBeInTheDocument();
      }
      for (const name of EVERY_VIEW) {
        expect(within(bar).getByRole('button', { name })).toBeInTheDocument();
      }
    }
    expect(within(bar).getByText('ChartLab')).toBeInTheDocument();
  });
});
