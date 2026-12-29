import { act, fireEvent, render, screen } from '@testing-library/react';

import type { Bar } from '../api/bars.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartLoad } from '../store/chartLoad.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { PeriodDialog } from './PeriodDialog.tsx';
import type { CursorBars } from './useCursors.ts';

const bar = (time: Bar['time']): Bar => ({
  time,
  open: 1,
  high: 1,
  low: 1,
  close: 1,
  volume: 1,
});

const open = (
  bars = ['2023-01-03', '2026-11-20'].map(bar),
  cursors: CursorBars = { A: null, B: null },
) => {
  const zone = 'America/New_York';
  useChartDataStore.setState({
    data: { bars, decimals: 2, hasVolume: true, views: [], gaps: [], zone, cursors },
  });
  useChartLoad.setState({ ready: true });
  render(<PeriodDialog />);
  act(() => {
    useUiStore.getState().openModal('period');
  });
};
const type = (name: string, day: string) => {
  const field = screen.getByRole('textbox', { name });
  fireEvent.change(field, { target: { value: day } });
  fireEvent.blur(field);
};
const draw = () => {
  fireEvent.click(screen.getByRole('button', { name: 'Draw the period' }));
};
const periods = () => useChartStore.getState().periods;

beforeEach(() => {
  useChartStore.setState(useChartStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
});
afterEach(() => {
  useChartDataStore.setState(useChartDataStore.getInitialState());
  useChartLoad.setState(useChartLoad.getInitialState());
});

describe('PeriodDialog', () => {
  it('asks a chart not loaded yet for its bars, and starts from them (DH2)', () => {
    render(<PeriodDialog />);
    expect(useChartLoad.getState().wanted).toBe(false);
    act(() => {
      useUiStore.getState().openModal('period');
    });
    expect(useChartLoad.getState().wanted).toBe(true);
    expect(screen.getByRole('status')).toHaveTextContent('Loading the chart…');
    act(() => {
      const data = { bars: ['2023-01-03', '2026-11-20'].map(bar), decimals: 2, hasVolume: true };
      useChartDataStore.setState({ data: { ...data, views: [], gaps: [] } });
      useChartLoad.setState({ ready: true });
    });
    expect(screen.getByRole('combobox', { name: 'Period' })).toHaveDisplayValue('2025');
  });

  it('draws the year before from 1 January, or another year of the chart', () => {
    open();
    const years = [...screen.getByRole('combobox', { name: 'Period' }).children];
    expect(years.map((o) => o.textContent)).toEqual(['2025', '2024', '2023', 'Exact dates']);
    fireEvent.change(screen.getByRole('combobox', { name: 'Period' }), {
      target: { value: '2024' },
    });
    expect(screen.getByRole('textbox', { name: 'First day' })).toHaveValue('01/01/2024');
    draw();
    expect(periods()).toEqual([{ start: '2024-01-01', end: '2024-12-31', over: '2026-01-01' }]);
    expect(useUiStore.getState().modal).toBeNull();
  });

  it('takes exact dates, and no last day', () => {
    open();
    type('First day', '16/03/2020');
    type('Last day (optional)', '');
    type('Drawn from', '02/02/2026');
    expect(screen.getByRole('combobox', { name: 'Period' })).toHaveValue('dates');
    draw();
    expect(periods()).toEqual([{ start: '2020-03-16', end: null, over: '2026-02-02' }]);
  });

  it('does not offer the year of a listing, which has no first days', () => {
    open(['2024-09-30', '2026-11-20'].map(bar));
    const years = [...screen.getByRole('combobox', { name: 'Period' }).children];
    expect(years.map((o) => o.textContent)).toEqual(['2025', 'Exact dates']);
  });

  it('offers on minutes only the years they can be loaded back to, else the month before', () => {
    // 390 bars a session: the ten sessions loaded say that 1 January 2025 is 190,000 bars back.
    useChartStore.setState({ interval: '1m' });
    const end = Date.UTC(2026, 11, 18, 21) / 1000;
    open(Array.from({ length: 3900 }, (_, i) => bar(end - (3899 - i) * 60 * 5.17)));
    expect(screen.getByRole('combobox', { name: 'Period' })).toHaveDisplayValue('Exact dates');
    draw();
    expect(periods()).toEqual([{ start: '2026-11-01', end: '2026-11-30', over: '2026-12-01' }]);
  });

  it('offers the cursors first, the earlier over the later, to the minute', () => {
    open([1_700_000_000, 1_705_000_000, 1_710_000_000].map(bar), { A: 2, B: 0 });
    expect(screen.getByRole('combobox', { name: 'Period' })).toHaveDisplayValue(
      'Cursors: B over A',
    );
    draw();
    expect(periods()).toEqual([{ start: 1_700_000_000, end: null, over: 1_710_000_000 }]);
  });

  it('says what is wrong with the dates, and that two is the most', () => {
    open();
    type('Drawn from', '01/01/2025');
    draw();
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Choose a first day before the day it is drawn from.',
    );
    type('Drawn from', '01/02/2026');
    type('Last day (optional)', '31/12/2024');
    draw();
    expect(screen.getByRole('alert')).toHaveTextContent('Choose a last day on or after');
    const one = { start: '2024-01-01', end: null, over: '2026-01-01' };
    act(() => {
      useChartStore.setState({ periods: [one, one] });
    });
    type('Last day (optional)', '');
    draw();
    expect(screen.getByRole('alert')).toHaveTextContent('2 earlier periods at most');
    expect(periods()).toHaveLength(2);
  });
});
