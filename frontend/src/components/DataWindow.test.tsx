import { fireEvent, screen, within } from '@testing-library/react';

import type { Bar } from '../api/bars.ts';
import { useChartDataStore, type ChartData } from '../store/chartDataStore.ts';
import { useCursorStore } from '../store/cursorStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { DataWindow } from './DataWindow.tsx';
import type { CursorBars } from './useCursors.ts';

const bar = (day: number, close: number, volume: number): Bar => ({
  time: `2026-03-${String(day).padStart(2, '0')}`,
  open: close,
  high: close + 2,
  low: close - 2,
  close,
  volume,
});
const BARS = [bar(9, 500, 80e6), bar(10, 510, 60e6), bar(11, 530, 52e6), bar(12, 520, 70e6)];

const output = (name: string, values: (number | null)[], style = {}, plot = 'line') => ({
  name,
  label: name,
  plot,
  style,
  color: '#123456',
  values,
  displayShift: 0,
});
const view = (label: string, overlay: boolean, ...outputs: ReturnType<typeof output>[]) => ({
  instance: { uid: label },
  label,
  spec: { overlay },
  outputs,
});
const VIEWS = [
  view('SMA 200', true, output('sma', [null, 480, 482, 484])),
  view('RSI 14', false, output('rsi', [40, 38, 71, 60])),
  view('Regimes', true, output('regime', [0, 1, 2, 2], {}, 'background')),
  view(
    'Of high',
    false,
    output('ratio', [0.9, 0.92, 0.95, 0.94], { format: 'fraction' }),
    output('flow', [-5, 1000, 3000, 0], { format: 'volume' }),
  ),
];

const show = (cursors: CursorBars, more: Partial<ChartData> = {}) => {
  useChartDataStore.setState({
    hoverIndex: null,
    data: {
      bars: BARS,
      decimals: 2,
      hasVolume: true,
      views: VIEWS as unknown as ChartData['views'],
      gaps: [],
      zone: 'America/New_York',
      cursors,
      ...more,
    },
  });
  return renderWithQuery(<DataWindow />);
};
/** A table row's cells by its name. */
const row = (name: string) =>
  within(screen.getByRole('row', { name: new RegExp(`^${name}`) }))
    .getAllByRole('cell')
    .map((cell) => cell.textContent);

beforeEach(() => {
  useCursorStore.getState().clear();
  useSettingsStore.setState(useSettingsStore.getInitialState());
});
afterEach(() => {
  useChartDataStore.setState(useChartDataStore.getInitialState());
});

describe('DataWindow', () => {
  it('lists the values of the last bar, its change before its volume', () => {
    show({ A: null, B: null });
    expect(screen.queryByRole('table')).toBeNull();
    const terms = screen.getAllByRole('term').map((t) => t.textContent);
    expect(terms.slice(0, 6)).toEqual(['Open', 'High', 'Low', 'Close', 'Change', 'Volume']);
    expect(screen.getByText('−10.00 (−1.89%)')).toBeInTheDocument();
    expect(screen.getByText('94.00%')).toBeInTheDocument();
  });

  it('writes every value at A, at B and from A to B (WV2)', () => {
    useCursorStore.setState({ A: '2026-03-10', B: '2026-03-11' });
    show({ A: 1, B: 2 });
    expect(row('Close')).toEqual(['510.00', '530.00', '+20.00 (+3.92%)']);
    expect(row('Volume')).toEqual(['60M', '52M', '−8M (−13.33%)']);
    // Over the price: a price, with its percent. In a pane of its own: the difference alone.
    expect(row('SMA 200')).toEqual(['480.00', '482.00', '+2.00 (+0.42%)']);
    expect(row('RSI 14')).toEqual(['38.00', '71.00', '+33.00']);
    // A background's value is a code: no difference between two.
    expect(row('Regimes')).toEqual(['1.00', '2.00', '—']);
    expect(row('ratio')).toEqual(['92.00%', '95.00%', '+3.00 pp']);
    expect(row('flow')).toEqual(['1K', '3K', '+2K']);
    expect(screen.getByText('1 bar, 1 day')).toBeInTheDocument();
  });

  it('is always B less A, and has nothing to say where a value is missing', () => {
    useCursorStore.setState({ A: '2026-03-11', B: '2026-03-09' });
    show({ A: 2, B: 0 });
    expect(row('Close')).toEqual(['530.00', '500.00', '−30.00 (−5.66%)']);
    expect(row('SMA 200')).toEqual(['482.00', '—', '—']);
  });

  it('says a cursor is outside the bars shown, as B is past a replay’s bar', () => {
    useCursorStore.setState({ A: '2026-03-10', B: '2026-04-20' });
    show({ A: 1, B: null });
    expect(screen.getByRole('status')).toHaveTextContent('B is outside the bars shown.');
    expect(row('Close')).toEqual(['510.00', '—', '—']);
  });

  it('moves a cursor a bar at a time or to a date, and takes it off', () => {
    useCursorStore.setState({ A: '2026-03-09', B: null });
    show({ A: 0, B: null });
    expect(screen.getByRole('button', { name: 'Cursor A one bar back' })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Cursor A one bar forward' }));
    expect(useCursorStore.getState().A).toBe('2026-03-10');
    const field = screen.getByRole('textbox', { name: 'Cursor B' });
    fireEvent.change(field, { target: { value: '12/03/2026' } });
    fireEvent.blur(field);
    expect(useCursorStore.getState().B).toBe('2026-03-12');
    fireEvent.click(screen.getByRole('button', { name: 'Remove the cursors' }));
    expect(useCursorStore.getState()).toMatchObject({ A: null, B: null });
  });

  it('places both on the bars on screen', () => {
    show({ A: null, B: null }, { visible: () => ({ from: -3, to: 40 }) });
    fireEvent.click(screen.getByRole('button', { name: 'Place cursors A and B' }));
    expect(useCursorStore.getState()).toMatchObject({ A: '2026-03-10', B: '2026-03-11' });
  });
});
