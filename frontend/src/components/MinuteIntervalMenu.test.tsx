import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { renderWithQuery as render, stubApi, SYMBOLS } from '../test/render.tsx';
import { MinuteIntervalMenu } from './MinuteIntervalMenu.tsx';

beforeEach(() => {
  stubApi({ '/api/symbols': { body: [...SYMBOLS, SYNTHETIC, WITH_SECONDS, PAIR] } });
  useChartStore.setState(useChartStore.getInitialState());
  useReplayStore.setState(useReplayStore.getInitialState());
});

const SYNTHETIC = {
  symbol: 'SYN:WALK',
  display: 'SYN:WALK',
  name: 'Random walk',
  type: 'synthetic',
  group: 'Synthetic',
  exchange: 'Synthetic',
  has_volume: true,
  decimals: 2,
};

const PAIR = {
  ...SYNTHETIC,
  symbol: 'SYN:AAPL_TSLA',
  display: 'AAPL/TSLA',
  exchange: 'Pair',
  legs: ['AAPL', 'TSLA'],
};

const WITH_SECONDS = {
  ...SYNTHETIC,
  symbol: 'SECS',
  display: 'SECS',
  type: 'stock',
  has_seconds: true,
};

describe('MinuteIntervalMenu', () => {
  it('lists the second intervals first for a symbol that has them', async () => {
    const user = userEvent.setup();
    useChartStore.setState({ symbol: 'SECS' });
    render(<MinuteIntervalMenu />);
    await vi.waitFor(async () => {
      await user.click(screen.getByRole('button', { name: 'Minute intervals' }));
      expect(screen.getByRole('menuitemradio', { name: /1 second/ })).toBeInTheDocument();
    });
    const items = screen.getAllByRole('menuitemradio').map((item) => item.textContent);
    expect(items.slice(0, 6)).toEqual([
      '1 secondSIP trades',
      '5 secondsSIP trades',
      '10 secondsSIP trades',
      '15 secondsSIP trades',
      '30 secondsSIP trades',
      '1 minute~30 days',
    ]);
    await user.click(screen.getByRole('menuitemradio', { name: /^5 seconds/ }));
    expect(useChartStore.getState().interval).toBe('5s');
    expect(screen.getByRole('button', { name: 'Minute intervals: 5 seconds' })).toHaveTextContent(
      '5s ▾',
    );
  });

  it('lists the minute intervals with the days the provider keeps', async () => {
    const user = userEvent.setup();
    render(<MinuteIntervalMenu />);
    const button = screen.getByRole('button', { name: 'Minute intervals' });
    expect(button).toHaveAttribute('aria-pressed', 'false');

    await user.click(button);

    expect(screen.getAllByRole('menuitemradio').map((item) => item.textContent)).toEqual([
      '1 minute~30 days',
      '2 minutes~30 days',
      '5 minutes~60 days',
      '10 minutes~60 days',
      '15 minutes~60 days',
      '30 minutes~60 days',
      '90 minutes~60 days',
    ]);
  });

  it('switches the chart to the picked interval and shows it pressed', async () => {
    const user = userEvent.setup();
    render(<MinuteIntervalMenu />);
    await user.click(screen.getByRole('button', { name: 'Minute intervals' }));
    await user.click(screen.getByRole('menuitemradio', { name: /15 minutes/ }));

    expect(useChartStore.getState().interval).toBe('15m');
    const button = screen.getByRole('button', { name: 'Minute intervals: 15 minutes' });
    expect(button).toHaveAttribute('aria-pressed', 'true');
    expect(button).toHaveTextContent('15m ▾');
  });

  it('is locked during a bar replay', () => {
    useReplayStore.setState({ mode: 'on' });
    render(<MinuteIntervalMenu />);
    expect(screen.getByRole('button', { name: 'Minute intervals' })).toBeDisabled();
  });

  it('is off on a synthetic symbol (1h bars at the finest)', async () => {
    useChartStore.setState({ symbol: 'SYN:WALK' });
    render(<MinuteIntervalMenu />);
    const button = screen.getByRole('button', { name: 'Minute intervals' });
    await vi.waitFor(() => {
      expect(button).toBeDisabled();
    });
  });

  it('is on for a pair: its legs have minute bars (LP7)', async () => {
    useChartStore.setState({ symbol: 'SYN:WALK' });
    render(<MinuteIntervalMenu />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: 'Minute intervals' })).toBeDisabled();
    });
    useChartStore.setState({ symbol: 'SYN:AAPL_TSLA' });
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: 'Minute intervals' })).toBeEnabled();
    });
  });
});
