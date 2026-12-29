import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { PriceFilePreview } from '../api/ledger.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { PricesDialog } from './PricesDialog.tsx';

const PREVIEW: PriceFilePreview = {
  headers: ['Date', 'NAV', 'Units'],
  day_column: 'Date',
  price_column: 'NAV',
  problem: null,
  times: null,
  rows: [
    { line: 2, day: '2026-01-31', price: 121, before: 121, error: null },
    { line: 3, day: '2026-02-28', price: 126, before: 125, error: null },
    { line: 4, day: '2026-03-31', price: 127, before: null, error: null },
    { line: 5, day: null, price: null, before: null, error: "'soon' is not a date" },
  ],
};

/** Every request's method, path and body; a preview answers `preview` of what was asked. */
function api(preview: (asked: Record<string, unknown>) => PriceFilePreview) {
  const sent: { method: string; path: string; body: Record<string, unknown> }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = input instanceof Request ? input.url : String(input);
      const body = JSON.parse(typeof init?.body === 'string' ? init.body : '{}') as Record<
        string,
        unknown
      >;
      const method = init?.method ?? 'GET';
      if (method !== 'GET') sent.push({ method, path, body });
      if (method === 'PUT') return Promise.resolve(new Response(null, { status: 204 }));
      return Promise.resolve(Response.json(method === 'POST' ? preview(body) : {}));
    }),
  );
  return sent;
}

async function pick(currency: 'ILS' | 'USD') {
  const user = userEvent.setup();
  renderWithQuery(<PricesDialog symbol="FUND" currency={currency} onClose={vi.fn()} />);
  await user.click(screen.getByRole('button', { name: 'From a CSV file…' }));
  await user.upload(screen.getByLabelText(/^CSV file/), new File(['x'], 'nav.csv'));
  await screen.findByRole('table', { name: 'Prices in the file' });
  return user;
}
const save = () => screen.getByRole('button', { name: /^Save/ });

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe('PriceFile', () => {
  it('saves what is new and what changes, only once the unit is said, and takes it back', async () => {
    const sent = api(() => PREVIEW);
    const user = await pick('ILS');
    expect(
      screen.getByText('1 new, 1 that replace a price of the same day', { exact: false }),
    ).toHaveTextContent('1 the same, 1 skipped.');
    // The skipped first, then the changed.
    const cells = screen.getAllByRole('row').map((r) => r.lastElementChild?.textContent);
    expect(cells).toEqual([
      'What happens',
      "Skipped: 'soon' is not a date",
      'Changes',
      'The same',
      'New',
    ]);
    expect(save()).toBeDisabled();
    await user.click(screen.getByRole('radio', { name: 'Agorot' }));
    await waitFor(() => {
      expect(save()).toBeEnabled();
    });
    expect(sent.at(-1)?.body).toMatchObject({ agorot: true });
    expect(save()).toHaveTextContent('Save 2 prices');
    await user.click(save());
    const put = () => sent.filter((s) => s.method === 'PUT').map((s) => s.body);
    await waitFor(() => {
      expect(put()).toEqual([
        {
          days: [
            { day: '2026-03-31', price: 127 },
            { day: '2026-02-28', price: 126 },
          ],
        },
      ]);
    });
    // Back on the list, with the focus in the dialog (its Esc and Tab need it).
    expect(await screen.findByLabelText(/^Price \(/)).toHaveFocus();
    const { toast } = useUiStore.getState();
    expect(toast?.message).toBe('2 prices of FUND saved');
    act(() => {
      toast?.action?.run();
    });
    await waitFor(() => {
      expect(put()[1]).toEqual({
        days: [
          { day: '2026-03-31', price: null },
          { day: '2026-02-28', price: 125 },
        ],
      });
    });
  });

  it('asks whether a file a hundred times off is in agorot', async () => {
    api((asked) => ({ ...PREVIEW, times: asked['agorot'] === true ? null : 100.2 }));
    const user = await pick('ILS');
    expect(screen.getByRole('status')).toHaveTextContent(
      'These prices are about 100 times the ones known. Is the file in agorot?',
    );
    await user.click(screen.getByRole('radio', { name: 'Agorot' }));
    await waitFor(() => {
      expect(screen.queryByRole('status')).not.toBeInTheDocument();
    });
  });

  it('asks no unit for a dollar holding, and nothing to save is not saved', async () => {
    api(() => ({ ...PREVIEW, rows: PREVIEW.rows.slice(0, 1) }));
    await pick('USD');
    expect(screen.queryByRole('radio')).not.toBeInTheDocument();
    expect(save()).toBeDisabled();
  });
});
