import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { chartAt, setGrid, setSync, useWorkspaceStore } from '../store/workspaceStore.ts';
import { jsonResponse, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { ActionMenu } from './ActionMenu.tsx';
import { useSymbolItems } from './useSymbolItems.ts';

const list = (name: string, symbols: string[]) => ({
  name,
  revision: 1,
  updated_at: '',
  sections: [{ title: 'All', symbols }],
});
const saved: unknown[] = [];

function Menu({ symbol }: { symbol: string }) {
  const items = useSymbolItems();
  return <ActionMenu label="Symbol" items={items(symbol)} onClose={() => undefined} />;
}

/** The menu's rows, once the lists are read (Add to … is the last to come). */
async function rows(symbol: string, add: boolean): Promise<string[]> {
  renderWithQuery(<Menu symbol={symbol} />);
  const labels = () => screen.getAllByRole('menuitem').map((i) => i.textContent);
  await waitFor(() => {
    expect(labels().some((l) => l.startsWith('Add to'))).toBe(add);
    expect(labels().at(-1)).toBe(`Copy ${symbol === '^GSPC' ? 'SPX' : symbol}`);
  });
  return labels();
}
const pick = (name: string | RegExp) =>
  userEvent.setup().click(screen.getByRole('menuitem', { name }));

beforeEach(() => {
  saved.length = 0;
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/symbol-notes': { body: { notes: [{ symbol: 'AAPL', note: 'x', updated_at: '' }] } },
    '/api/watchlists/holdings': { body: { watchlists: [list('Holdings: IBKR', ['AAPL'])] } },
    '/api/watchlists/Tech': (_url, init) => {
      saved.push(JSON.parse(init?.body as string));
      return jsonResponse({ ...list('Tech', []), revision: 2 });
    },
    '/api/watchlists': { body: { watchlists: [list('Tech', ['AAPL'])] } },
  });
  useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
  useChartStore.setState({ symbol: 'AAPL' });
  useWatchlistStore.setState({ active: 'Tech' });
  useUiStore.setState({ ...useUiStore.getInitialState(), view: 'markets' });
});
afterEach(() => {
  useReplayStore.setState(useReplayStore.getInitialState());
  useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
  vi.unstubAllGlobals();
});

test('one chart: a symbol is charted, put beside it, or added to the open list', async () => {
  expect(await rows('^GSPC', true)).toEqual([
    'Open on the chart',
    'Open beside the chart',
    'Open its page',
    'Create alert…',
    'Add note…',
    'Add to Tech',
    'Copy SPX',
  ]);
  await pick('Open on the chart');
  expect(useUiStore.getState().view).toBe('chart');
  expect(useChartStore.getState().symbol).toBe('^GSPC');
  await pick('Add to Tech');
  expect(useUiStore.getState().toast?.message).toBe('Added SPX to Tech');
  await waitFor(() => {
    expect(saved).toMatchObject([{ sections: [{ symbols: ['AAPL', '^GSPC'] }] }]);
  });
  // Now in the list: nothing to add.
  expect(screen.queryByRole('menuitem', { name: /^Add to/ })).toBeNull();
});

test('beside the chart: the screen is split and the first chart stays as it is', async () => {
  await rows('TSLA', true);
  await pick('Open beside the chart');
  expect(useWorkspaceStore.getState()).toMatchObject({ grid: '1x2', active: 1 });
  expect(useChartStore.getState().symbol).toBe('TSLA');
  expect(chartAt(0)?.chart.symbol).toBe('AAPL');
  expect(useUiStore.getState().view).toBe('chart');
});

test('several charts: each other one is named by its place and symbol', async () => {
  setGrid('2x2');
  act(() => {
    useChartStore.setState({ symbol: 'TSLA' });
  });
  expect((await rows('^GSPC', true)).slice(1, 4)).toEqual([
    'Open in chart 2 (AAPL)',
    'Open in chart 3 (AAPL)',
    'Open in chart 4 (AAPL)',
  ]);
  await pick(/^Open in chart 3/);
  expect(useWorkspaceStore.getState().active).toBe(2);
  expect(useChartStore.getState().symbol).toBe('^GSPC');
  expect(chartAt(0)?.chart.symbol).toBe('TSLA');
});

test('a replay holds the other charts; a shared symbol leaves them out', async () => {
  useReplayStore.setState({ mode: 'on', symbol: 'AAPL' });
  await rows('TSLA', true);
  const beside = screen.getByRole('menuitem', { name: /Open beside the chart/ });
  expect(beside).toHaveAttribute('aria-disabled', 'true');
  expect(beside).toHaveTextContent('after the replay');
  act(() => {
    setSync('symbol', true);
  });
  expect(screen.queryByRole('menuitem', { name: /beside/ })).toBeNull();
});

test('a symbol’s page opens at its address, but not while a replay of it is on (WV7)', async () => {
  useReplayStore.setState({ mode: 'on', symbol: 'AAPL' });
  await rows('TSLA', true);
  await pick('Open its page');
  expect(useUiStore.getState()).toMatchObject({ view: 'symbol', pageTabs: { symbol: 'TSLA' } });
  act(() => {
    useReplayStore.setState({ symbol: 'TSLA' });
  });
  const page = screen.getByRole('menuitem', { name: /Open its page/ });
  expect(page).toHaveAttribute('aria-disabled', 'true');
  expect(page).toHaveTextContent('after the replay');
});

test('an account’s holdings list takes no symbol (XY16); an alert opens on the one picked', async () => {
  useWatchlistStore.setState({ active: 'Holdings: IBKR' });
  const labels = await rows('TSLA', false);
  expect(labels).toContain('Add note…');
  await pick('Create alert…');
  expect(useUiStore.getState()).toMatchObject({ modal: 'alert', symbolSeed: 'TSLA' });
});

test('a symbol with a note offers to edit it', async () => {
  renderWithQuery(<Menu symbol="AAPL" />);
  expect(await screen.findByRole('menuitem', { name: 'Edit note…' })).toBeVisible();
});
