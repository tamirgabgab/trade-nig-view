import { fireEvent, screen } from '@testing-library/react';

import { useSettingsStore } from '../store/settingsStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { ChartContextMenu } from './ChartContextMenu.tsx';
import { NUMBER_DEFAULTS } from './formatNumber.ts';

afterEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

describe('ChartContextMenu', () => {
  it('copies a plain number whatever the thousands separator (DEF1)', () => {
    useSettingsStore.getState().set({ numbers: { ...NUMBER_DEFAULTS, grouping: 'space' } });
    const writeText = vi.fn(() => Promise.resolve());
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    renderWithQuery(
      <ChartContextMenu
        at={{ x: 10, y: 10, price: 6910.394 }}
        decimals={2}
        forecastBar={null}
        attrs={{ 'data-closing': undefined, inert: false }}
        onClose={() => undefined}
        onResetView={() => undefined}
      />,
    );
    fireEvent.click(screen.getByRole('menuitem', { name: 'Copy price 6 910.39' }));
    expect(writeText).toHaveBeenCalledWith('6910.39');
  });
});
