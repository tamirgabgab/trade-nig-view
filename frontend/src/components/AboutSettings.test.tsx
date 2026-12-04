import { render, screen } from '@testing-library/react';

import { AboutSettings } from './AboutSettings.tsx';

describe('AboutSettings (ADR 0101)', () => {
  it('shows the attribution notice, the link to TradingView and the licence', () => {
    render(<AboutSettings />);
    expect(
      screen.getByText('TradingView Lightweight Charts™ — Copyright (c) 2025 TradingView, Inc.'),
    ).toBeVisible();
    expect(screen.getByRole('link', { name: 'tradingview.com' })).toHaveAttribute(
      'href',
      'https://www.tradingview.com/',
    );
    expect(screen.getByRole('link', { name: 'Apache License, Version 2.0' })).toHaveAttribute(
      'href',
      'https://www.apache.org/licenses/LICENSE-2.0',
    );
  });
});
