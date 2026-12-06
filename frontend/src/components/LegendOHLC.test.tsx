import { render, screen } from '@testing-library/react';

import { LegendOHLC } from './LegendOHLC.tsx';
import type { LegendValues } from './legendValues.ts';

const VALUES: LegendValues = {
  time: '2026-11-20',
  open: 23.49,
  high: 23.62,
  low: 23.32,
  close: 23.56,
  volume: 11_770_000,
  change: 0.18,
  changePct: 0.77,
};

const legend = (compact: 'close' | 'bar' | null, show: 'both' | 'ohlc' | 'change' = 'both') =>
  render(
    <LegendOHLC
      title={compact === null ? 'Apple Inc.' : 'AAPL'}
      name="Apple Inc."
      interval="1D"
      exchange="NASDAQ"
      values={VALUES}
      decimals={2}
      hasVolume
      about="Information Technology"
      compact={compact}
      show={show}
    />,
  );

describe('LegendOHLC', () => {
  it('shows the bar, the exchange, the about line and the volume in full', () => {
    legend(null);
    const shown = screen.getByLabelText('Price legend');
    expect(shown).toHaveTextContent('Apple Inc. · 1D · NASDAQ');
    expect(shown).toHaveTextContent('O23.49');
    expect(shown).toHaveTextContent('Information Technology');
    expect(shown).toHaveTextContent('Vol');
  });

  it("a small chart's line: symbol, interval, close and change; the name in its tooltip", () => {
    legend('close');
    const shown = screen.getByLabelText('Price legend');
    expect(shown).toHaveTextContent(/^AAPL · 1DC23\.56\+0\.18 \(\+0\.77%\)$/);
    expect(screen.getByText('AAPL · 1D')).toHaveAttribute('title', 'Apple Inc.');
  });

  it('with the pointer on the chart the line shows the whole bar', () => {
    legend('bar');
    const shown = screen.getByLabelText('Price legend');
    expect(shown).toHaveTextContent('O23.49H23.62L23.32C23.56');
    expect(shown).not.toHaveTextContent('NASDAQ');
    expect(shown).not.toHaveTextContent('Vol');
  });

  it('Legend values (DEF4): OHLC only, or the change only', () => {
    legend(null, 'ohlc');
    const shown = screen.getByLabelText('Price legend');
    expect(shown).toHaveTextContent('O23.49H23.62L23.32C23.56');
    expect(shown).not.toHaveTextContent('+0.18');
    legend('close', 'change');
    const line = screen.getAllByLabelText('Price legend')[1];
    expect(line).toHaveTextContent(/^AAPL · 1D\+0\.18 \(\+0\.77%\)$/);
  });
});
