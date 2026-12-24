import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { IntervalDialog } from './IntervalDialog.tsx';

const open = () => {
  stubApi({ '/api/symbols': { body: SYMBOLS } });
  useUiStore.setState({ ...useUiStore.getInitialState(), modal: 'interval' });
  useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
  renderWithQuery(<IntervalDialog />);
  return screen.getByRole('textbox', { name: 'Interval of the chart' });
};

afterEach(() => {
  useReplayStore.setState(useReplayStore.getInitialState());
});

it('charts the interval typed on Enter; a wrong one is said and stays open', async () => {
  const field = open();
  expect(field).toHaveFocus();
  await userEvent.type(field, '7{Enter}');
  expect(screen.getByRole('alert')).toHaveTextContent('There is no “7” interval.');
  expect(field).toBeInvalid();
  await userEvent.clear(field);
  expect(screen.queryByRole('alert')).toBeNull();
  await userEvent.type(field, '4h{Enter}');
  expect(useChartStore.getState().interval).toBe('4h');
  expect(screen.queryByRole('dialog')).toBeNull();
});

it('says that a bar replay locks it', async () => {
  const field = open();
  useReplayStore.setState({ mode: 'on' });
  await userEvent.type(field, 'W{Enter}');
  expect(screen.getByRole('alert')).toHaveTextContent('Locked during bar replay.');
  expect(useChartStore.getState().interval).toBe('1D');
});
