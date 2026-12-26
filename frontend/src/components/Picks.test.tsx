import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { activateChart, setGrid, useWorkspaceStore } from '../store/workspaceStore.ts';
import {
  defaultWatchlists,
  jsonResponse,
  renderWithQuery,
  stubApi,
  SYMBOLS,
} from '../test/render.tsx';
import { PickBar } from './PickBar.tsx';
import { PickBox } from './PickBox.tsx';
import { PickedListDialog } from './PickedListDialog.tsx';
import { useRowPicks, type PickRow } from './useRowPicks.ts';

const ROWS: PickRow[] = ['AAPL', 'TSLA', 'GBPUSD=X', '^GSPC', 'BTC-USD'].map((symbol) => ({
  id: symbol,
  symbol,
}));

let charted: string[] = [];

/** A list as the four are: a row's click charts it, and it has a button of its own. */
function List({ rows = ROWS, list = 'one' }: { rows?: readonly PickRow[]; list?: string }) {
  const picks = useRowPicks(rows, list);
  return (
    <>
      <table>
        <tbody>
          {rows.map((r) => (
            <tr
              key={r.id}
              {...picks.row(r.id)}
              onClick={() => {
                charted.push(r.symbol);
              }}
            >
              <td>
                <button type="button" data-symbol-menu={r.symbol}>
                  {r.id}
                </button>
                <PickBox picks={picks} id={r.id} name={r.id} />
              </td>
              <td>
                <button type="button">Sell {r.id}</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <PickBar picks={picks} />
      <PickedListDialog />
      <output data-testid="picked">{picks.symbols.join(' ')}</output>
    </>
  );
}

const picked = () => screen.getByTestId('picked').textContent;
const box = (id: string) => screen.getByRole('checkbox', { name: `Select ${id}` });
const bar = () => within(screen.getByRole('toolbar', { name: 'Selected symbols' }));
const click = (id: string, keys: object = {}) => {
  fireEvent.click(screen.getByRole('button', { name: id }), keys);
};

beforeEach(() => {
  charted = [];
  useUiStore.setState(useUiStore.getInitialState());
  useChartStore.setState({ ...useChartStore.getInitialState(), symbol: 'NVDA' });
  useWatchlistStore.setState(useWatchlistStore.getInitialState());
  useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
  stubApi({ '/api/symbols': { body: SYMBOLS } });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

it('Ctrl+click picks a row, Shift+click a range, and a plain click still charts it (WV3)', () => {
  renderWithQuery(<List />);
  click('AAPL');
  expect(charted).toEqual(['AAPL']);
  expect(screen.queryByRole('toolbar')).toBeNull();

  click('TSLA', { ctrlKey: true });
  click('BTC-USD', { shiftKey: true });
  expect(picked()).toBe('TSLA GBPUSD=X ^GSPC BTC-USD');
  click('GBPUSD=X', { metaKey: true }); // let go again
  expect(picked()).toBe('TSLA ^GSPC BTC-USD');
  expect(bar().getByRole('status')).toHaveTextContent('3 selected');
  expect(charted).toEqual(['AAPL']);

  // A row's own button is not a pick; the box is one, and with Shift a range from the last pick.
  click('Sell AAPL', { ctrlKey: true });
  expect(picked()).toBe('TSLA ^GSPC BTC-USD');
  charted = [];
  fireEvent.click(box('AAPL'));
  fireEvent.click(box('GBPUSD=X'), { shiftKey: true });
  expect(picked()).toBe('AAPL TSLA GBPUSD=X ^GSPC BTC-USD');
  expect(charted).toEqual([]);
  expect(box('AAPL')).toBeChecked();

  fireEvent.click(bar().getByRole('button', { name: 'Clear the selection' }));
  expect(screen.queryByRole('toolbar')).toBeNull();
  expect(screen.getByRole('button', { name: 'AAPL' })).toHaveFocus(); // the first one picked
});

it('keeps only rows that are shown, starts afresh in another list, and counts a symbol once', () => {
  function Host() {
    const [at, setAt] = useState(0);
    const two = [
      { id: '1:AAPL', symbol: 'AAPL' },
      { id: '2:AAPL', symbol: 'AAPL' },
    ];
    return (
      <>
        <button
          type="button"
          onClick={() => {
            setAt(at + 1);
          }}
        >
          Next
        </button>
        {at < 2 ? <List rows={at === 0 ? ROWS : ROWS.slice(1)} /> : <List rows={two} list="two" />}
      </>
    );
  }
  renderWithQuery(<Host />);
  click('AAPL', { ctrlKey: true });
  click('TSLA', { ctrlKey: true });
  expect(picked()).toBe('AAPL TSLA');
  click('Next');
  expect(picked()).toBe('TSLA');
  click('Next');
  expect(picked()).toBe('');
  click('1:AAPL', { ctrlKey: true });
  click('2:AAPL', { ctrlKey: true });
  expect(picked()).toBe('AAPL');
});

it('compares the picked symbols alone with the chart’s, and Undo brings the earlier ones back', () => {
  useChartStore.setState({ symbol: 'AAPL', compare: ['^GSPC'], scaleMode: 'log' });
  useUiStore.setState({ view: 'markets' });
  renderWithQuery(<List />);
  const compare = () => bar().getByRole('button', { name: 'Compare' });

  click('AAPL', { ctrlKey: true }); // the chart's own symbol: nothing to compare it with
  expect(compare()).toBeDisabled();
  expect(compare()).toHaveAttribute('title', "AAPL is the chart's symbol: pick another");
  click('BTC-USD', { shiftKey: true }); // four others
  expect(compare()).toHaveAttribute('title', '3 compared symbols at most');
  click('GBPUSD=X', { ctrlKey: true });
  fireEvent.click(compare());
  expect(useChartStore.getState()).toMatchObject({
    symbol: 'AAPL',
    compare: ['TSLA', '^GSPC', 'BTC-USD'],
    scaleMode: 'percent',
  });
  expect(useUiStore.getState().view).toBe('chart');

  act(() => {
    useUiStore.getState().toast?.action?.run();
  });
  expect(useChartStore.getState()).toMatchObject({ compare: ['^GSPC'], scaleMode: 'log' });

  // The chart shows an earlier line's symbol since: Undo does not draw it against itself.
  fireEvent.click(compare());
  act(() => {
    useChartStore.getState().setSymbol('^GSPC');
    useUiStore.getState().toast?.action?.run();
  });
  expect(useChartStore.getState()).toMatchObject({ symbol: '^GSPC', compare: [] });
  act(() => {
    useChartStore.setState({ symbol: 'AAPL', compare: ['^GSPC'] });
  });

  // Another chart is the active one since: the lines come back on the one they left.
  act(() => {
    setGrid('1x2');
  });
  fireEvent.click(compare());
  act(() => {
    activateChart(1);
    useChartStore.setState({ symbol: 'BTC-USD', compare: ['TSLA'] });
    useUiStore.getState().toast?.action?.run();
  });
  expect(useWorkspaceStore.getState().active).toBe(0);
  expect(useChartStore.getState()).toMatchObject({ symbol: 'AAPL', compare: ['^GSPC'] });
  expect(useWorkspaceStore.getState().charts[1]?.chart).toMatchObject({ compare: ['TSLA'] });

  act(() => {
    useUiStore.setState({ scaleLock: 'the spread is at or below 0' });
  });
  expect(compare()).toHaveAttribute('title', 'the spread is at or below 0');
});

it('adds the picked symbols to a list in one save, with Undo, or makes a new one', async () => {
  const saved: { name: string; symbols: string[] }[] = [];
  const save = (url: URL, init?: RequestInit) => {
    const body = JSON.parse(init?.body as string) as {
      revision: number;
      sections: { title: string; symbols: string[] }[];
    };
    const name = decodeURIComponent(url.pathname.split('/').at(-1) ?? '');
    saved.push({ name, symbols: body.sections.flatMap((s) => s.symbols) });
    return jsonResponse({ name, revision: body.revision + 1, sections: body.sections });
  };
  const mine = {
    name: 'Mine',
    revision: 1,
    updated_at: '',
    schema_version: 1,
    sections: [{ title: 'A', symbols: ['TSLA'] }],
  };
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/watchlists': { body: { watchlists: [...defaultWatchlists().watchlists, mine] } },
    '/api/watchlists/Mine': save,
    '/api/watchlists/Picked': save,
  });
  const user = userEvent.setup();
  renderWithQuery(<List />);
  click('TSLA', { ctrlKey: true });
  await user.click(bar().getByRole('button', { name: 'Add to…' }));
  expect(await screen.findByRole('menuitem', { name: /^Mine/ })).toHaveAttribute(
    'aria-disabled',
    'true',
  );
  await user.keyboard('{Escape}');

  click('AAPL', { ctrlKey: true });
  await user.click(bar().getByRole('button', { name: 'Add to…' }));
  await user.click(screen.getByRole('menuitem', { name: 'Mine' }));
  await waitFor(() => {
    expect(saved).toEqual([{ name: 'Mine', symbols: ['TSLA', 'AAPL'] }]);
  });
  expect(useUiStore.getState().toast?.message).toBe('Added AAPL to Mine');
  act(() => {
    useUiStore.getState().toast?.action?.run();
  });
  await waitFor(() => {
    expect(saved.at(-1)).toEqual({ name: 'Mine', symbols: ['TSLA'] }); // it was there before
  });

  await user.click(bar().getByRole('button', { name: 'Add to…' }));
  await user.click(screen.getByRole('menuitem', { name: 'New watchlist…' }));
  const dialog = within(screen.getByRole('dialog', { name: 'Create a watchlist of AAPL, TSLA' }));
  await user.type(dialog.getByRole('textbox', { name: 'List name' }), 'Picked');
  await user.click(dialog.getByRole('button', { name: 'Create list' }));
  await waitFor(() => {
    expect(saved.at(-1)).toEqual({ name: 'Picked', symbols: ['AAPL', 'TSLA'] });
  });
  expect(useWatchlistStore.getState().active).toBe('Picked');
});
