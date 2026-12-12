import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery as render, stubApi, SYMBOLS } from '../test/render.tsx';
import { BottomBar } from './BottomBar.tsx';

beforeEach(() => {
  stubApi({
    '/api/symbols': {
      body: SYMBOLS.map((s) => ({
        ...s,
        has_extended_hours: s.symbol === 'AAPL',
        has_seconds: s.symbol === 'AAPL',
      })),
    },
    '/api/health': { body: { status: 'ok', version: '0', offline: true, providers: [] } },
  });
  useChartStore.setState({ ...useChartStore.getInitialState(), symbol: 'AAPL', interval: '5m' });
});

describe('BottomBar ETH', () => {
  it('switches the extended hours on a US stock from 1m to 30m', async () => {
    const user = userEvent.setup();
    render(<BottomBar />);
    const eth = screen.getByRole('button', { name: 'Extended trading hours' });
    await vi.waitFor(() => {
      expect(eth).toBeEnabled();
    });
    expect(eth).toHaveAttribute('aria-pressed', 'false');
    await user.click(eth);
    expect(useChartStore.getState().extended).toBe(true);
    expect(eth).toHaveAttribute('aria-pressed', 'true');
  });

  it('is off on an hourly chart and on an index, keeping the setting', async () => {
    useChartStore.setState({ interval: '1h', extended: true });
    const { unmount } = render(<BottomBar />);
    const eth = screen.getByRole('button', { name: 'Extended trading hours' });
    await vi.waitFor(() => {
      expect(eth).toBeDisabled();
    });
    expect(eth).toHaveAttribute('aria-pressed', 'false');
    unmount();
    useChartStore.setState({ symbol: '^GSPC', interval: '5m' });
    render(<BottomBar />);
    expect(screen.getByRole('button', { name: 'Extended trading hours' })).toBeDisabled();
    expect(useChartStore.getState().extended).toBe(true);
  });
});

describe('BottomBar SPR', () => {
  it('turns the spread pane on for bars to the second of a symbol with quotes', async () => {
    const user = userEvent.setup();
    useChartStore.setState({ interval: '5s' });
    render(<BottomBar />);
    const spr = screen.getByRole('button', { name: 'Bid-ask spread pane' });
    await vi.waitFor(() => {
      expect(spr).toBeEnabled();
    });
    await user.click(spr);
    expect(useChartStore.getState().spread).toBe(true);
    expect(spr).toHaveAttribute('aria-pressed', 'true');
  });

  it('is off on a minute chart, keeping the setting', async () => {
    useChartStore.setState({ interval: '1m', spread: true });
    render(<BottomBar />);
    const spr = screen.getByRole('button', { name: 'Bid-ask spread pane' });
    await vi.waitFor(() => {
      expect(spr).toHaveAttribute(
        'title',
        'Bid-ask spread pane: 1s to 30s bars of US stocks and ETFs (by time of day: Data quality)',
      );
    });
    expect(spr).toBeDisabled();
    expect(spr).toHaveAttribute('aria-pressed', 'false');
    expect(useChartStore.getState().spread).toBe(true);
  });
});

describe('BottomBar credit', () => {
  it('ends with the chart library’s attribution link (ADR 0101)', () => {
    render(<BottomBar />);
    expect(screen.getByRole('link', { name: 'Charts by TradingView' })).toHaveAttribute(
      'href',
      'https://www.tradingview.com/',
    );
  });
});

describe('BottomBar scale (LP7)', () => {
  it('toggles Indexed to 100, exclusive with % and log', async () => {
    const user = userEvent.setup();
    render(<BottomBar />);
    const indexed = screen.getByRole('button', { name: 'Indexed to 100 scale' });
    await user.click(screen.getByRole('button', { name: 'Percent scale' }));
    await user.click(indexed);
    expect(useChartStore.getState().scaleMode).toBe('indexed');
    expect(indexed).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Percent scale' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
    await user.click(indexed);
    expect(useChartStore.getState().scaleMode).toBe('normal');
  });
});

describe('BottomBar scale lock (LP7)', () => {
  it('turns the log, % and indexed scales off with the reason on a spread at or below zero', () => {
    useUiStore.setState({ scaleLock: 'AAPL-SPY has values at or below zero' });
    render(<BottomBar />);
    for (const name of ['Percent scale', 'Indexed to 100 scale', 'Logarithmic scale']) {
      const button = screen.getByRole('button', { name });
      expect(button).toBeDisabled();
      expect(button).toHaveAttribute('title', 'AAPL-SPY has values at or below zero');
    }
    useUiStore.setState({ scaleLock: null });
  });
});
