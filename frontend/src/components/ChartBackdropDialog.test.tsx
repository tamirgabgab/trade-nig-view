import { fireEvent, screen, within } from '@testing-library/react';

import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { activateChart, setGrid, useWorkspaceStore } from '../store/workspaceStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { ChartBackdropDialog } from './ChartBackdropDialog.tsx';
import { setSymbolNames } from './symbolName.ts';

beforeEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useChartStore.setState(useChartStore.getInitialState());
  useIndicatorStore.setState(useIndicatorStore.getInitialState());
  useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
  useUiStore.setState({ modal: null });
});

const pick = (name: string) => {
  fireEvent.click(
    within(screen.getByRole('group', { name: 'Chart background' })).getByRole('radio', { name }),
  );
};

describe("one chart's background (ER5)", () => {
  it('sets the chart it was opened on, and As in Settings gives it back to Settings', () => {
    useSettingsStore.getState().set({ backdrop: 'topo' });
    useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
    setGrid('1x2');
    useUiStore.getState().openChartBackdrop(1);
    renderWithQuery(<ChartBackdropDialog />);

    expect(
      screen.getByRole('dialog', { name: 'Background · Chart 2 · AAPL · 1D' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'As in Settings' })).toBeChecked();
    pick('Dots');
    expect(useWorkspaceStore.getState().charts[1]?.chart.backdrop).toBe('dots');
    expect(useChartStore.getState().backdrop).toBeNull(); // the active chart keeps Settings'
    expect(screen.getByRole('radio', { name: 'Dots' })).toBeChecked();

    pick('As in Settings');
    expect(useWorkspaceStore.getState().charts[1]?.chart.backdrop).toBeNull();
    expect(useSettingsStore.getState().backdrop).toBe('topo');
  });

  it("the active chart's own background goes with it to another place in the grid", () => {
    setGrid('1x2');
    useUiStore.getState().openChartBackdrop(0);
    renderWithQuery(<ChartBackdropDialog />);
    pick('Grain');
    expect(useChartStore.getState().backdrop).toBe('grain');
    activateChart(1);
    expect(useWorkspaceStore.getState().charts[0]?.chart.backdrop).toBe('grain');
    expect(useChartStore.getState().backdrop).toBeNull();
  });

  it('is titled with the short name of the symbol (FL1)', () => {
    setSymbolNames([{ symbol: '^GSPC', display: 'SPX' }]);
    useChartStore.setState({ symbol: '^GSPC' });
    useUiStore.getState().openChartBackdrop(0);
    renderWithQuery(<ChartBackdropDialog />);
    expect(screen.getByRole('dialog', { name: 'Background · SPX · 1D' })).toBeInTheDocument();
  });

  it('says where to add a picture when the chart takes My image without one', () => {
    useUiStore.getState().openChartBackdrop(0);
    renderWithQuery(<ChartBackdropDialog />);
    expect(screen.getByRole('dialog', { name: 'Background · AAPL · 1D' })).toBeInTheDocument();
    pick('My image');
    expect(screen.getByText(/No image yet/)).toBeInTheDocument();
  });
});
