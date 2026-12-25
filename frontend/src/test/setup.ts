import '@testing-library/jest-dom/vitest';
import { cleanup, configure } from '@testing-library/react';
import { afterEach } from 'vitest';

import { setSymbolNames } from '../components/symbolName.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useDeskStore } from '../store/deskStore.ts';
import { useNoteDrafts } from '../store/noteDraftStore.ts';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';

// findBy and waitFor give up after a second by default. A query that retries after a second, or
// the first load of a lazy panel, then races that limit, and a slow CI runner (Windows) loses.
configure({ asyncUtilTimeout: 4000 });

afterEach(() => {
  cleanup();
  // Shared by the chart and the side panels: no crosshair or data leaks into the next test.
  useChartDataStore.setState(useChartDataStore.getInitialState());
  // A tab's choices the Desk shares: each test starts from the defaults.
  useDeskStore.setState(useDeskStore.getInitialState());
  // The Portfolio's account, currency and year, kept for the session (WV6).
  usePortfolioScope.setState(usePortfolioScope.getInitialState());
  // The day notes typed and not saved (WV6).
  useNoteDrafts.setState({}, true);
  // The names last read from /api/symbols are a module value (FL1).
  setSymbolNames([]);
});

// jsdom does not lay out, so it has no scrollIntoView (the command palette keeps its pick in view).
Element.prototype.scrollIntoView = () => undefined;
