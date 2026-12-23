import { fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, QUOTES, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { SymbolCard } from './SymbolCard.tsx';
import { SymbolNoteDialog } from './SymbolNoteDialog.tsx';
import { SymbolNoteLine } from './SymbolNoteLine.tsx';
import { Watchlist } from './Watchlist.tsx';

let notes: { symbol: string; note: string; updated_at: string }[] = [];
const sent: { method: string; path: string; body: unknown }[] = [];

beforeEach(() => {
  notes = [];
  sent.length = 0;
  const note = (url: URL, init?: RequestInit) => {
    const symbol = decodeURIComponent(url.pathname.split('/').pop() ?? '');
    const body: unknown = init?.body === undefined ? null : JSON.parse(init.body as string);
    sent.push({ method: init?.method ?? 'GET', path: url.pathname, body });
    notes = notes.filter((n) => n.symbol !== symbol);
    if (init?.method === 'DELETE') return Promise.resolve(new Response(null, { status: 204 }));
    const saved = {
      symbol,
      note: (body as { note: string }).note,
      updated_at: '2026-12-18T10:00:00Z',
    };
    notes.push(saved);
    return jsonResponse(saved);
  };
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/symbol-notes': () => jsonResponse({ notes }),
    '/api/symbol-notes/AAPL': note,
  });
  useChartStore.setState({ symbol: 'AAPL' });
  useUiStore.setState({ modal: null });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('A symbol note (SA1)', () => {
  it('is added from the symbol card, then shown there and on the legend', async () => {
    const user = userEvent.setup();
    renderWithQuery(
      <>
        <SymbolCard />
        <SymbolNoteLine symbol="AAPL" />
        <SymbolNoteDialog />
      </>,
    );
    await user.click(await screen.findByRole('button', { name: 'Add note' }));
    const dialog = await screen.findByRole('dialog', { name: 'Note on AAPL' });
    const box = within(dialog).getByRole('textbox');
    expect(box).toHaveAttribute('dir', 'auto');
    expect(box).toHaveAttribute('maxlength', '500');
    expect(within(dialog).queryByRole('button', { name: 'Delete note' })).not.toBeInTheDocument();
    await user.type(box, 'דוחות ביום חמישי');
    await user.click(within(dialog).getByRole('button', { name: 'Save note' }));

    expect(sent).toEqual([
      { method: 'PUT', path: '/api/symbol-notes/AAPL', body: { note: 'דוחות ביום חמישי' } },
    ]);
    const card = screen.getByRole('region', { name: 'Symbol details' });
    expect(await within(card).findByText('דוחות ביום חמישי')).toHaveAttribute('dir', 'auto');
    expect(card).toHaveTextContent('Updated 18/12/2026');
    expect(screen.getByTestId('symbol-note')).toHaveTextContent('דוחות ביום חמישי');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it("is deleted from the legend's editor", async () => {
    notes = [{ symbol: 'AAPL', note: 'Old', updated_at: '2026-12-01T10:00:00Z' }];
    const user = userEvent.setup();
    renderWithQuery(
      <>
        <SymbolNoteLine symbol="AAPL" />
        <SymbolNoteDialog />
      </>,
    );
    await user.click(await screen.findByRole('button', { name: 'Edit the note on AAPL' }));
    const dialog = await screen.findByRole('dialog', { name: 'Note on AAPL' });
    expect(within(dialog).getByRole('textbox')).toHaveValue('Old');
    await user.click(within(dialog).getByRole('button', { name: 'Delete note' }));
    expect(sent.map((s) => s.method)).toEqual(['DELETE']);
    await vi.waitFor(() => {
      expect(screen.queryByTestId('symbol-note')).not.toBeInTheDocument();
    });
  });

  it('is added from the menu of its watchlist row, which has the focus again after (FL1)', async () => {
    const user = userEvent.setup();
    const { container } = renderWithQuery(
      <>
        <Watchlist />
        <SymbolNoteDialog />
      </>,
    );
    await screen.findByText('342.56');
    const row = container.querySelector('[data-symbol="AAPL"]') as HTMLElement;
    fireEvent.contextMenu(row);
    await user.click(screen.getByRole('menuitem', { name: 'Add note…' }));
    const dialog = await screen.findByRole('dialog', { name: 'Note on AAPL' });
    await user.type(within(dialog).getByRole('textbox'), 'Watch 200');
    await user.click(within(dialog).getByRole('button', { name: 'Save note' }));
    expect(await within(row).findByRole('img', { name: 'Note: Watch 200' })).toBeInTheDocument();
    expect(row).toHaveFocus();
  });

  it('marks its watchlist row, the note as the tooltip', async () => {
    notes = [{ symbol: 'AAPL', note: 'Watch 200', updated_at: '2026-12-01T10:00:00Z' }];
    const { container } = renderWithQuery(<Watchlist />);
    await screen.findByText('342.56');
    const row = container.querySelector('[data-symbol="AAPL"]');
    expect(row?.querySelector('[aria-label="Note: Watch 200"]')).toHaveAttribute(
      'title',
      'Watch 200',
    );
    expect(container.querySelector('[data-symbol="MSFT"] [aria-label^="Note"]')).toBeNull();
  });
});
