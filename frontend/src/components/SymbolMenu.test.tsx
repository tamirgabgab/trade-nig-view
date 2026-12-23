import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { axeViolations } from '../test/axe.ts';
import { renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { SymbolMenu } from './SymbolMenu.tsx';

const show = async () => {
  const view = renderWithQuery(
    <>
      <button type="button" data-symbol-menu="^GSPC">
        <span>SPX</span>
      </button>
      <button type="button" data-symbol-menu="AAPL">
        AAPL
      </button>
      <button type="button" data-symbol-menu="GONE">
        GONE
      </button>
      <p>beside</p>
      <button
        type="button"
        data-symbol-menu="AAPL"
        onContextMenu={(event) => {
          event.preventDefault();
        }}
      >
        its own menu
      </button>
      <SymbolMenu />
    </>,
  );
  // The symbols are in: until then every right-click is the browser's.
  await waitFor(() => {
    fireEvent.contextMenu(screen.getByText('AAPL'));
    expect(screen.getByRole('menu', { name: 'Symbol' })).toBeVisible();
  });
  await userEvent.keyboard('{Escape}');
  return view;
};
/** Whether the browser's own menu would open. */
const browsers = (text: string) => fireEvent.contextMenu(screen.getByText(text));

beforeEach(() => {
  stubApi({ '/api/symbols': { body: SYMBOLS } });
  useUiStore.setState(useUiStore.getInitialState());
  useChartStore.setState({ symbol: 'AAPL' });
});

describe('SymbolMenu (FL1)', () => {
  it('opens on a marked symbol, from inside it too, and charts it', async () => {
    const { container } = await show();
    expect(browsers('SPX')).toBe(false);
    expect(screen.getByRole('menuitem', { name: 'Copy SPX' })).toBeVisible();
    expect(await axeViolations(container, 'dark')).toEqual([]);
    await userEvent.click(screen.getByRole('menuitem', { name: 'Open on the chart' }));
    expect(useChartStore.getState().symbol).toBe('^GSPC');
    expect(screen.queryByRole('menu')).toBeNull();
  });

  it('leaves the rest to the browser: beside a symbol, one the app lacks, a menu of its own', async () => {
    await show();
    expect(browsers('beside')).toBe(true);
    expect(browsers('GONE')).toBe(true);
    browsers('its own menu');
    expect(screen.queryByRole('menu')).toBeNull();
  });

  it('gives the focus back after Esc and a pick; a second right-click moves to its symbol', async () => {
    await show();
    const spx = screen.getByRole('button', { name: 'SPX' });
    browsers('SPX');
    await userEvent.keyboard('{Escape}');
    expect(spx).toHaveFocus();
    await userEvent.pointer({ keys: '[MouseRight]', target: spx });
    const aapl = screen.getByRole('button', { name: 'AAPL' });
    await userEvent.pointer({ keys: '[MouseRight]', target: aapl });
    expect(screen.getAllByRole('menu')).toHaveLength(1);
    await userEvent.click(screen.getByRole('menuitem', { name: 'Copy AAPL' }));
    expect(aapl).toHaveFocus();
  });
});
