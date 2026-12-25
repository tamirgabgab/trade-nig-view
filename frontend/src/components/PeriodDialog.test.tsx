import { act, fireEvent, render, screen } from '@testing-library/react';

import type { Bar } from '../api/bars.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useCursorStore } from '../store/cursorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { PeriodDialog } from './PeriodDialog.tsx';

const bar = (time: Bar['time']): Bar => ({
  time,
  open: 1,
  high: 1,
  low: 1,
  close: 1,
  volume: 1,
});

const open = (bars = ['2023-05-01', '2026-11-20'].map(bar)) => {
  useChartDataStore.setState({
    data: { bars, decimals: 2, hasVolume: true, views: [], gaps: [], zone: 'America/New_York' },
  });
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
  useCursorStore.getState().clear();
});
afterEach(() => {
  useChartDataStore.setState(useChartDataStore.getInitialState());
});

describe('PeriodDialog', () => {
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

  it('offers the cursors first, the earlier over the later, to the minute', () => {
    useCursorStore.setState({ A: 1_710_000_000, B: 1_700_000_000 });
    open();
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
