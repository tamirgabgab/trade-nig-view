import { act, waitFor } from '@testing-library/react';

import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, QUOTES, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { NUMBER_DEFAULTS } from './formatNumber.ts';
import { WindowTitle } from './WindowTitle.tsx';

/** The symbols whose quote was asked for, one entry a request. */
let asked: string[];

function serve(unread = 0, quotes: readonly { symbol: string }[] = QUOTES) {
  asked = [];
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/inbox': { body: { messages: [], unread } },
    '/api/quotes': (url) => {
      const symbol = url.searchParams.get('symbols') ?? '';
      asked.push(symbol);
      return jsonResponse(quotes.filter((q) => q.symbol === symbol));
    },
  });
}

const titled = (title: string) =>
  waitFor(() => {
    expect(document.title).toBe(title);
  });

beforeEach(() => {
  // index.html's own title: React's comes before it, so it is the one the browser shows.
  document.head.innerHTML = '<title>ChartLab</title>';
  useUiStore.setState({ view: 'chart' });
  useChartStore.setState({ symbol: 'AAPL' });
  serve();
});

afterEach(() => {
  useSettingsStore.setState({ numbers: NUMBER_DEFAULTS });
  vi.unstubAllGlobals();
});

describe('WindowTitle (FL1)', () => {
  it('names the chart’s symbol with its price, at its own digits, and the day’s change', async () => {
    renderWithQuery(<WindowTitle />);
    await titled('AAPL 342.56 −1.90% · ChartLab');
    act(() => {
      useChartStore.setState({ symbol: 'GBPUSD=X' });
    });
    await titled('GBPUSD 1.30809 +0.05% · ChartLab');
  });

  it('keeps a loss’s minus under Red only, a title having no colour, and brackets it', async () => {
    useSettingsStore.setState({ numbers: { ...NUMBER_DEFAULTS, negative: 'red' } });
    const { unmount } = renderWithQuery(<WindowTitle />);
    await titled('AAPL 342.56 −1.90% · ChartLab');
    unmount();
    useSettingsStore.setState({ numbers: { ...NUMBER_DEFAULTS, negative: 'parens' } });
    renderWithQuery(<WindowTitle />);
    await titled('AAPL 342.56 (1.90%) · ChartLab');
  });

  it('is the symbol alone until its own quote is in, not under the last symbol’s price', async () => {
    renderWithQuery(<WindowTitle />);
    await titled('AAPL 342.56 −1.90% · ChartLab');
    act(() => {
      useChartStore.setState({ symbol: '^GSPC' });
    });
    expect(document.title).toBe('SPX · ChartLab');
    await titled('SPX 6,910.39 −3.70% · ChartLab');
  });

  it('shows no price for a quote that failed, and the price alone without a change', async () => {
    useChartStore.setState({ symbol: 'TSLA' });
    const { client, unmount } = renderWithQuery(<WindowTitle />);
    await waitFor(() => {
      expect(client.getQueryData(['quotes', ['TSLA']])).toHaveLength(1);
    });
    expect(document.title).toBe('TSLA · ChartLab');
    unmount();
    const first = QUOTES.map((q) => ({ ...q, last: 412.3 })); // a first bar: no change yet
    serve(0, first);
    renderWithQuery(<WindowTitle />);
    await titled('TSLA 412.30 · ChartLab');
  });

  it('is a page’s name alone: the price stays with the chart, and is asked for only there', async () => {
    renderWithQuery(<WindowTitle />);
    await titled('AAPL 342.56 −1.90% · ChartLab');
    for (const [view, name] of [
      ['portfolio', 'Portfolio'],
      ['research', 'Sectors'],
      ['board', 'Watch board'],
    ] as const) {
      act(() => {
        useUiStore.setState({ view });
      });
      expect(document.title).toBe(`${name} · ChartLab`);
    }
    expect(asked).toEqual(['AAPL']);
  });

  it('starts with the bell’s unread count, 99+ above 99', async () => {
    useUiStore.setState({ view: 'portfolio' });
    serve(3);
    const { unmount } = renderWithQuery(<WindowTitle />);
    await titled('(3) Portfolio · ChartLab');
    unmount();
    serve(100);
    renderWithQuery(<WindowTitle />);
    await titled('(99+) Portfolio · ChartLab');
  });
});
