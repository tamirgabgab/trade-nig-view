import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubFetchJson } from '../test/render.tsx';
import { format, HIDDEN } from './formatNumber.ts';
import { TopToolbar } from './TopToolbar.tsx';

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
  useSettingsStore.setState(useSettingsStore.getInitialState());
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
  'Hide amounts',
  'Show keyboard shortcuts',
  'Settings',
  /^(Enter|Exit) fullscreen$/,
];

describe('TopToolbar', () => {
  it('hides the amounts with one button, on in every view until it is pressed again (QW5)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<TopToolbar />);
    const button = screen.getByRole('button', { name: 'Hide amounts' });
    expect(button).toHaveAttribute('aria-pressed', 'false');
    await user.click(button);
    expect(button).toHaveAttribute('aria-pressed', 'true');
    expect(useSettingsStore.getState().privacy.hide_amounts).toBe(true);
    expect(format(1234, 'money')).toBe(HIDDEN);
    // Off the chart the bar says so in words.
    await user.click(screen.getByRole('button', { name: 'Sectors' }));
    expect(button).toHaveTextContent('Amounts hidden');
    await user.click(button);
    expect(format(1234, 'money')).toBe('1,234.00');
  });

  it('switches views; the open one is current', async () => {
    const user = userEvent.setup();
    renderWithQuery(<TopToolbar />);
    const views = screen.getByRole('navigation', { name: 'Views' });
    const button = (name: string) => within(views).getByRole('button', { name });
    expect(button('Chart')).toHaveAttribute('aria-current', 'page');

    await user.click(button('Sectors'));
    expect(useUiStore.getState().view).toBe('research');
    expect(button('Sectors')).toHaveAttribute('aria-current', 'page');
    expect(button('Chart')).not.toHaveAttribute('aria-current');

    // The current view again stays where it is (no toggle back, as the old Research button did).
    await user.click(button('Sectors'));
    expect(useUiStore.getState().view).toBe('research');

    await user.click(button('Markets'));
    expect(useUiStore.getState().view).toBe('markets');

    await user.click(button('Planner'));
    expect(useUiStore.getState().view).toBe('planner');
    await user.click(button('Chart'));
    expect(useUiStore.getState().view).toBe('chart');
  });

  it("shows the chart's controls on the chart only", async () => {
    const user = userEvent.setup();
    renderWithQuery(<TopToolbar />);
    const bar = screen.getByRole('toolbar', { name: 'App toolbar' });
    for (const name of [...CHART_ONLY, ...EVERY_VIEW]) {
      expect(within(bar).getByRole('button', { name })).toBeInTheDocument();
    }
    for (const view of ['Sectors', 'Planner']) {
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
