import { act, screen } from '@testing-library/react';

import { renderWithQuery } from '../test/render.tsx';
import userEvent from '@testing-library/user-event';

import { newDrawing } from '../drawings/manager.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { DrawingSettingsPanel } from './DrawingSettingsPanel.tsx';

const line = newDrawing('horizontal_line', [{ time: 1, price: 10 }], 'a');

beforeEach(() => {
  useMyDefaults.setState(useMyDefaults.getInitialState());
  useDrawingStore.setState(useDrawingStore.getInitialState(), true);
  useDrawingStore.getState().load('AAPL', 1, [line]);
  useUiStore.setState(useUiStore.getInitialState());
  useUiStore.getState().openDrawingSettings('a');
});

describe('DrawingSettingsPanel', () => {
  it('edits the anchor price, and follows a drag made on the chart', async () => {
    const user = userEvent.setup();
    renderWithQuery(<DrawingSettingsPanel />);
    const price = screen.getByRole('spinbutton');
    expect(price).toHaveValue(10);

    await user.clear(price);
    await user.type(price, '12.5');
    expect(useDrawingStore.getState().drawings[0]?.points[0]?.price).toBe(12.5);

    await user.tab();
    act(() => {
      useDrawingStore.getState().update('a', (d) => ({
        ...d,
        points: [{ time: 1, price: 20 }],
      }));
    });
    expect(price).toHaveValue(20);
  });

  it('a new volume profile takes Settings › Chart’s rows, then keeps its own (DEF12)', async () => {
    const user = userEvent.setup();
    const s = useSettingsStore.getState();
    s.set({ chart: { ...s.chart, profile: { rows: 40, valueAreaPct: 80, widthPct: 25 } } });
    const profile = newDrawing(
      'volume_profile',
      [
        { time: 1, price: 10 },
        { time: 2, price: 11 },
      ],
      'v',
    );
    expect(profile.props).toEqual({ rows: 40, value_area_pct: 80 });
    useDrawingStore.getState().load('AAPL', 1, [profile]);
    useUiStore.getState().openDrawingSettings('v');
    renderWithQuery(<DrawingSettingsPanel />);
    const rows = screen.getByRole('spinbutton', { name: 'Rows' });
    expect(rows).toHaveValue(40);
    await user.clear(rows);
    await user.type(rows, '60');
    await user.tab();
    expect(useDrawingStore.getState().drawings[0]?.props.rows).toBe(60);
    // Settings never moves a drawing already made.
    act(() => {
      s.set({ chart: { ...s.chart, profile: { rows: 12, valueAreaPct: 70, widthPct: 25 } } });
    });
    expect(useDrawingStore.getState().drawings[0]?.props).toEqual({ rows: 60, value_area_pct: 80 });
    useSettingsStore.setState(useSettingsStore.getInitialState());
  });

  it("shows a dragged price rounded to the symbol's tick, keeping the stored one (F-3)", () => {
    useChartDataStore.setState({
      data: { bars: [], decimals: 2, hasVolume: false, views: [], gaps: [] },
    });
    act(() => {
      useDrawingStore.getState().update('a', (d) => ({
        ...d,
        points: [{ time: 1, price: 22.422522013 }],
      }));
    });
    renderWithQuery(<DrawingSettingsPanel />);
    expect(screen.getByRole('spinbutton')).toHaveValue(22.42);
    expect(useDrawingStore.getState().drawings[0]?.points[0]?.price).toBe(22.422522013);
    useChartDataStore.setState(useChartDataStore.getInitialState());
  });
  it('saves its look as the tool’s my default; Reset puts the app’s back, with Undo (DEF10)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<DrawingSettingsPanel />);
    await user.selectOptions(screen.getByLabelText('Line width'), '3');
    await user.click(screen.getByRole('button', { name: 'Save as my default' }));
    expect(useMyDefaults.getState().drawings.horizontal_line).toEqual({
      line_color: '#2962FF',
      line_width: 3,
      line_style: 'solid',
    });
    expect(newDrawing('horizontal_line', [], 'b').style.line_width).toBe(3);

    await user.click(screen.getByRole('button', { name: 'Reset to app default' }));
    expect(useMyDefaults.getState().drawings.horizontal_line).toBeUndefined();
    expect(useDrawingStore.getState().drawings[0]?.style.line_width).toBe(2);
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    expect(useMyDefaults.getState().drawings.horizontal_line?.line_width).toBe(3);
    expect(useDrawingStore.getState().drawings[0]?.style.line_width).toBe(3);
  });

  it('remembers the look set by hand for the next drawing of its tool; Use my default forgets it (SA1)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<DrawingSettingsPanel />);
    await user.selectOptions(screen.getByLabelText('Line width'), '4');
    const last = useDrawingStore.getState().lastStyle;
    expect(last.horizontal_line?.line_width).toBe(4);
    // The next horizontal line starts with it; another tool does not.
    expect(newDrawing('horizontal_line', [], 'b', {}, last).style.line_width).toBe(4);
    expect(newDrawing('trend_line', [], 'c', {}, last).style.line_width).toBe(2);

    // The last look wins over my default.
    useMyDefaults.getState().saveDrawing('horizontal_line', {
      line_color: '#112233',
      line_width: 3,
      line_style: 'dotted',
    });
    expect(
      newDrawing('horizontal_line', [], 'd', {}, useDrawingStore.getState().lastStyle).style,
    ).toEqual({ line_color: '#2962FF', line_width: 4, line_style: 'solid' });

    await user.click(screen.getByRole('button', { name: 'Use my default' }));
    expect(useDrawingStore.getState().lastStyle.horizontal_line).toBeUndefined();
    expect(useDrawingStore.getState().drawings[0]?.style).toEqual({
      line_color: '#112233',
      line_width: 3,
      line_style: 'dotted',
    });
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    expect(useDrawingStore.getState().lastStyle.horizontal_line?.line_width).toBe(4);
    expect(useDrawingStore.getState().drawings[0]?.style.line_width).toBe(4);

    await user.click(screen.getByRole('button', { name: 'Reset to app default' }));
    expect(useDrawingStore.getState().lastStyle.horizontal_line).toBeUndefined();
  });

  it('a change that is not a look (a move, a lock) is not remembered', () => {
    useDrawingStore.getState().update('a', (d) => ({ ...d, locked: true }));
    expect(useDrawingStore.getState().lastStyle).toEqual({});
  });
});
