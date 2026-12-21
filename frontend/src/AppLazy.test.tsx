import { act, screen } from '@testing-library/react';

import { App } from './App.tsx';
import { useUiStore } from './store/uiStore.ts';
import {
  AAPL_BARS,
  barsBody,
  HEALTH_OK,
  QUOTES,
  renderWithQuery,
  stubApi,
  SYMBOLS,
} from './test/render.tsx';

// A file of its own: React.lazy keeps a page once loaded, so this test may not share its modules
// with any test that opened the planner before it (V7-2).
vi.mock('./chart/ChartEngine.ts', () => import('./test/fakeChartEngine.ts'));

afterEach(() => {
  vi.unstubAllGlobals();
});

it('loads the planner with its first visit, not with the chart (V0-3)', async () => {
  stubApi({
    '/api/health': { body: HEALTH_OK },
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
  });
  renderWithQuery(<App />);
  act(() => {
    useUiStore.getState().setView('planner');
  });
  expect(screen.getByText('Loading the planner…')).toHaveAttribute('role', 'status');
  // V6-9: shown only after 300 ms (global.css), so a fast load does not flash it.
  expect(screen.getByText('Loading the planner…')).toHaveAttribute('data-late');
  // The lazy chunk is the whole Planner: on a busy Windows runner its import can pass the default
  // 4 s (CI, 2026-12-21).
  expect(
    await screen.findByRole('region', { name: 'Planner' }, { timeout: 12_000 }),
  ).toBeInTheDocument();
});
