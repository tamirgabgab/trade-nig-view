import { act, fireEvent, screen } from '@testing-library/react';

import { GENERAL_DEFAULTS } from '../store/generalSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { axeViolations } from '../test/axe.ts';
import { renderWithQuery, stubApi, QUOTES, SYMBOLS } from '../test/render.tsx';
import { listedAt, placeBy } from './listedSymbol.ts';
import { QuickLook } from './QuickLook.tsx';

const BARS = {
  symbol: 'AAPL',
  interval: '1D',
  adjusted: true,
  timezone: 'America/New_York',
  source: 'yahoo',
  stale: false,
  has_more_before: true,
  warnings: [],
  bars: ['2025-12-01', '2026-03-30', '2026-03-31'].map((time, i) => ({
    time,
    open: 1,
    high: 1,
    low: 1,
    close: 100 + i,
    volume: 1,
  })),
};

const api = () => {
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/symbol-notes': {
      body: {
        notes: [
          { symbol: 'AAPL', note: 'Buy more under $150', updated_at: '2026-01-02T00:00:00Z' },
        ],
      },
    },
    '/api/quotes': { body: QUOTES },
    '/api/bars': { body: BARS },
    '/api/calendar': {
      body: {
        events: [
          {
            date: '2026-04-30',
            kind: 'earnings',
            symbol: 'AAPL',
            title: 'Earnings',
            source: 'yahoo',
            when: null,
          },
        ],
        pending: [],
      },
    },
  });
};

const list = (
  <>
    <table>
      <tbody>
        <tr title="Apple, the row's own tooltip">
          <th scope="row">
            <button type="button" data-symbol-menu="AAPL" title="Chart AAPL">
              AAPL
            </button>
          </th>
          <td>its other cell</td>
        </tr>
        <tr>
          <td>
            <button type="button" data-symbol-menu="GONE">
              GONE
            </button>
          </td>
        </tr>
        <tr>
          <td>a pair</td>
          <td data-symbol-menu="AAPL">one</td>
          <td data-symbol-menu="^GSPC">two</td>
        </tr>
      </tbody>
    </table>
    <p>beside</p>
    <QuickLook />
  </>
);

const asked = () =>
  vi
    .mocked(fetch)
    .mock.calls.map(([url]) => url as string)
    .filter((url) => !/symbols$|symbol-notes$/.test(url));
const symbol = () => screen.getByRole('button', { name: 'AAPL' });
const over = (at: string | HTMLElement) =>
  fireEvent.pointerOver(typeof at === 'string' ? screen.getByText(at) : at, {
    pointerType: 'mouse',
    clientX: 10,
  });
const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const card = () => screen.queryByRole('region', { name: 'Quick look: AAPL' });

beforeEach(async () => {
  vi.useFakeTimers({ now: new Date('2026-04-01T15:00:00Z') });
  api();
  useSettingsStore.setState({ general: GENERAL_DEFAULTS });
  renderWithQuery(list);
  await wait(50); // the symbols are in
});
afterEach(() => {
  vi.useRealTimers();
});

describe('QuickLook (QW6)', () => {
  it('opens after a rest anywhere on the row, and asks for nothing before', async () => {
    over('its other cell');
    await wait(390);
    expect(card()).toBeNull();
    expect(asked()).toEqual([]);
    await wait(20);
    expect(card()).toBeVisible();
    await wait(50);
    expect(card()).toHaveTextContent('AAPL Apple Inc.');
    expect(card()).toHaveTextContent('342.56 USD −6.65 (−1.90%)');
    expect(card()).toHaveTextContent('30/04/2026: AAPL earnings');
    expect(card()).toHaveTextContent('Buy more under $150');
    // The last three months alone: the bar of December is not of them.
    expect(card()?.querySelector('polyline')?.getAttribute('points')?.split(' ')).toHaveLength(2);
    expect(asked()).toHaveLength(3); // the quote, the bars and the events, once each
    vi.useRealTimers();
    expect(await axeViolations(document.body, 'dark')).toEqual([]);
  });

  it('a row passed over, a press on it and a symbol the app lacks open nothing', async () => {
    over('its other cell');
    await wait(300);
    over('beside');
    await wait(500);
    over('GONE');
    await wait(500);
    over('its other cell');
    fireEvent.pointerDown(screen.getByText('its other cell'));
    fireEvent.pointerMove(screen.getByText('its other cell'), { pointerType: 'mouse' });
    await wait(500);
    expect(card()).toBeNull();
    expect(asked()).toEqual([]);
  });

  it('closes when the mouse leaves the row and on Esc, which stays with it', async () => {
    const heard = vi.fn();
    window.addEventListener('keydown', heard);
    over('its other cell');
    await wait(450);
    over(symbol()); // the same row
    expect(card()).toBeVisible();
    over('beside');
    expect(card()).toBeNull();
    over(symbol());
    await wait(450);
    fireEvent.keyDown(document.body, { key: 'Escape' });
    expect(card()).toBeNull();
    expect(heard).not.toHaveBeenCalled();
    // Dismissed: it does not come back before the row is left.
    fireEvent.pointerMove(symbol(), { pointerType: 'mouse' });
    await wait(500);
    expect(card()).toBeNull();
    window.removeEventListener('keydown', heard);
  });

  it('Alt+Q opens it on the focused row and closes it, with the mouse’s opening off too', async () => {
    act(() => {
      useSettingsStore.setState({ general: { ...GENERAL_DEFAULTS, quickLook: false } });
    });
    over('its other cell');
    await wait(500);
    expect(card()).toBeNull();
    const press = () =>
      fireEvent.keyDown(document.activeElement ?? document.body, {
        code: 'KeyQ',
        key: 'q',
        altKey: true,
      });
    press(); // nothing is focused
    expect(card()).toBeNull();
    symbol().focus();
    press();
    expect(card()).toBeVisible();
    over('beside'); // the key's card is not the mouse's
    expect(card()).toBeVisible();
    fireEvent.keyDown(document.body, { key: 'Alt' });
    press();
    expect(card()).toBeNull();
  });

  it('puts the browser’s own tooltips away while it is open', async () => {
    const row = screen.getByText('its other cell').closest('tr');
    const titles = () => [row?.title, symbol().title];
    const before = titles();
    over(symbol());
    await wait(450);
    expect(titles()).toEqual(['', '']);
    over('beside');
    expect(titles()).toEqual(before);
  });
});

describe('listedAt and placeBy', () => {
  it('a row that marks two symbols is of neither', () => {
    expect(listedAt(screen.getByText('a pair'))).toBeNull();
    expect(listedAt(screen.getByText('two'))?.symbol).toBe('^GSPC');
  });

  it('never covers its own row', () => {
    const at = (tag: string, box: [left: number, top: number, right: number, bottom: number]) => {
      const row = document.createElement(tag);
      const [left, top, right, bottom] = box;
      row.getBoundingClientRect = () => ({ left, top, right, bottom }) as DOMRect;
      return placeBy(row, 500);
    };
    // jsdom's window: 1024 × 768. A row of the side panel, a narrow table's, a wide one's.
    expect(at('tr', [700, 100, 1000, 130])).toMatchObject({ left: 404, top: 100 });
    expect(at('tr', [700, 600, 1000, 630])).toMatchObject({ left: 404, bottom: 138 });
    expect(at('tr', [60, 100, 600, 130])).toMatchObject({ left: 608, top: 100 });
    expect(at('tr', [60, 100, 1000, 130])).toMatchObject({ left: 356, top: 138 });
    expect(at('button', [700, 600, 740, 630])).toMatchObject({ left: 356, bottom: 176 });
    // A map's tile with no room under or over it; a wide one has none beside it either.
    expect(at('button', [60, 100, 500, 700])).toMatchObject({ left: 508, top: 100 });
    expect(at('button', [60, 100, 1000, 540])).toMatchObject({ top: 'auto', bottom: 8 });
    expect(at('button', [60, 300, 1000, 740])).toMatchObject({ top: 8, bottom: 'auto' });
    // A focused row that was scrolled away, over the window and under it.
    expect(at('tr', [700, -400, 1000, -370])).toMatchObject({ left: 404, top: 8 });
    expect(at('tr', [700, 900, 1000, 930])).toMatchObject({ left: 404, bottom: 8 });
    expect(at('tr', [60, -400, 1000, -370])).toMatchObject({ top: 8, bottom: 'auto' });
  });
});
