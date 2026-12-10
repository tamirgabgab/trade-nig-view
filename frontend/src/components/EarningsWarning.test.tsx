import { screen } from '@testing-library/react';

import { DEFAULT_STYLE, type Drawing } from '../drawings/types.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { EarningsWarning } from './EarningsWarning.tsx';

const DAY = 86_400;
const PLAN: Drawing = {
  id: 'p',
  type: 'trade_plan',
  points: [
    { time: 100 * DAY, price: 100 },
    { time: 105 * DAY, price: 105 },
    { time: 100 * DAY, price: 97.5 },
  ],
  style: DEFAULT_STYLE,
  props: {},
  locked: false,
  hidden: false,
  z: 0,
  created_at: '',
  updated_at: '',
};

function answer(status: string, text: string) {
  const asked: unknown[] = [];
  stubApi({
    '/api/earnings/check': (_url, init) => {
      asked.push(JSON.parse(init?.body as string));
      return jsonResponse({ status, text, end: null, report: null });
    },
  });
  return asked;
}

beforeEach(() => {
  useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
  const bars = Array.from({ length: 10 }, (_, i) => ({ time: (98 + i) * DAY }));
  useChartDataStore.setState({ data: { bars, decimals: 2 } } as never);
  useDrawingStore.setState({ drawings: [PLAN], selectedId: 'p' });
});

it('warns of a report inside the drawn trade', async () => {
  const asked = answer('inside', 'Earnings inside the trade: 2026-12-07, after the close');
  renderWithQuery(<EarningsWarning />);
  expect(await screen.findByText('Earnings')).toBeInTheDocument();
  // The date in Settings › Dates' format, as every date on screen (ADR 0079, DEF2; DT16).
  expect(screen.getByLabelText('Earnings')).toHaveTextContent('07/12/2026, after the close');
  expect(asked[0]).toEqual({
    symbol: 'AAPL',
    interval: '1D',
    entry_time: 100 * DAY,
    bars: 5,
    flat_by: null,
  });
});

it('says unknown with no date, never a silent pass', async () => {
  answer('unknown', 'Earnings date unknown: none entered (News tab)');
  renderWithQuery(<EarningsWarning />);
  expect(await screen.findByText('Unknown')).toBeInTheDocument();
  expect(screen.getByLabelText('Earnings')).toHaveTextContent('none entered (News tab)');
});

it('shows nothing for a symbol with no earnings', async () => {
  const asked = answer('none', 'No earnings');
  const { container } = renderWithQuery(<EarningsWarning />);
  await vi.waitFor(() => {
    expect(asked).toHaveLength(1);
  });
  expect(container).toBeEmptyDOMElement();
});
