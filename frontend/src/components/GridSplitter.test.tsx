import { act, fireEvent, render, screen } from '@testing-library/react';

import { usePanelWidthStore } from '../store/panelWidthStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { GridSplitter } from './GridSplitter.tsx';

beforeEach(() => {
  usePanelWidthStore.setState({ columns: 500, rows: 500 });
  useSettingsStore.setState(useSettingsStore.getInitialState());
  // jsdom has no pointer capture.
  HTMLElement.prototype.setPointerCapture = vi.fn();
});

/** The grid the line lies in: 1000 × 800 px at (100, 50). */
function inGrid(split: 'columns' | 'rows') {
  render(
    <div data-testid="grid">
      <GridSplitter split={split} />
    </div>,
  );
  vi.spyOn(screen.getByTestId('grid'), 'getBoundingClientRect').mockReturnValue(
    new DOMRect(100, 50, 1000, 800),
  );
}

describe('GridSplitter', () => {
  it('follows a drag across the grid, from a quarter to three quarters of it', () => {
    inGrid('columns');
    const line = screen.getByRole('separator', { name: 'Resize the chart columns' });
    fireEvent.pointerDown(line, { clientX: 600, pointerId: 1 });
    fireEvent.pointerMove(line, { clientX: 400, pointerId: 1 });
    expect(usePanelWidthStore.getState().columns).toBe(300);
    expect(line).toHaveAttribute('aria-valuenow', '30');
    fireEvent.pointerMove(line, { clientX: 120, pointerId: 1 });
    expect(usePanelWidthStore.getState().columns).toBe(250);
    fireEvent.pointerMove(line, { clientX: 1090, pointerId: 1 });
    expect(usePanelWidthStore.getState().columns).toBe(750);
    fireEvent.pointerUp(line, { pointerId: 1 });
    fireEvent.pointerMove(line, { clientX: 600, pointerId: 1 });
    expect(usePanelWidthStore.getState().columns).toBe(750); // no drag
  });

  it('moves the rows by ↑/↓ and goes back to Settings’ split on a double click (DEF4)', () => {
    inGrid('rows');
    const line = screen.getByRole('separator', { name: 'Resize the chart rows' });
    fireEvent.keyDown(line, { key: 'ArrowDown' });
    expect(usePanelWidthStore.getState().rows).toBe(525);
    fireEvent.keyDown(line, { key: 'ArrowLeft' }); // across, not along: ignored
    expect(usePanelWidthStore.getState().rows).toBe(525);
    fireEvent.doubleClick(line);
    expect(usePanelWidthStore.getState().rows).toBeNull();
    expect(line).toHaveAttribute('aria-valuenow', '50');
    const chart = useSettingsStore.getState().chart;
    act(() => {
      useSettingsStore.getState().set({ chart: { ...chart, split: { columns: 500, rows: 300 } } });
    });
    expect(line).toHaveAttribute('aria-valuenow', '30');
  });
});
