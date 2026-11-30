import { render, screen } from '@testing-library/react';

import { useLiveStore } from '../api/live.ts';
import { LiveBadge } from './LiveBadge.tsx';

describe('LiveBadge', () => {
  it('shows nothing without a stream', () => {
    useLiveStore.setState({ status: null });
    const { container } = render(<LiveBadge />);
    expect(container).toBeEmptyDOMElement();
  });

  it('says what is live and from where', () => {
    useLiveStore.setState({
      status: { state: 'live', detail: '', streamed: ['AAPL', 'SPY'], polled: ['XOM'] },
    });
    render(<LiveBadge />);
    const badge = screen.getByRole('status', { name: 'Live' });
    expect(badge).toHaveAttribute('data-state', 'ok');
    expect(badge.title).toContain('2 symbols trade by trade, 1 every 5 s');
    expect(badge.title).toContain('IEX');
  });

  it('gives the reason when the stream is off', () => {
    useLiveStore.setState({
      status: { state: 'error', detail: 'Alpaca rejected the keys', streamed: [], polled: [] },
    });
    render(<LiveBadge />);
    expect(screen.getByRole('status', { name: 'Live off' })).toHaveAttribute(
      'title',
      'Alpaca rejected the keys',
    );
  });
});
