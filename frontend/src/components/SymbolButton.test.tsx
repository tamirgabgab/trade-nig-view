import { fireEvent, render, screen } from '@testing-library/react';

import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { SymbolButton } from './SymbolButton.tsx';
import { setSymbolNames } from './symbolName.ts';

describe('SymbolButton (FL1)', () => {
  beforeEach(() => {
    setSymbolNames([{ symbol: 'BTC-USD', display: 'BTC' }]);
    useChartStore.setState({ symbol: 'AAPL' });
    useUiStore.setState({ view: 'portfolio' });
  });

  it("shows the symbol's name and opens the symbol on the chart", () => {
    render(<SymbolButton symbol="BTC-USD" />);
    const button = screen.getByRole('button', { name: 'BTC' });
    expect(button).toHaveAttribute('data-symbol-menu', 'BTC-USD');
    fireEvent.click(button);
    expect(useChartStore.getState().symbol).toBe('BTC-USD');
    expect(useUiStore.getState().view).toBe('chart');
  });

  it('shows what the user typed, and still acts on the symbol', () => {
    render(<SymbolButton symbol="BTC-USD" text="btc-usd" />);
    const button = screen.getByRole('button', { name: 'btc-usd' });
    expect(button).toHaveAttribute('data-symbol-menu', 'BTC-USD');
    fireEvent.click(button);
    expect(useChartStore.getState().symbol).toBe('BTC-USD');
  });
});
