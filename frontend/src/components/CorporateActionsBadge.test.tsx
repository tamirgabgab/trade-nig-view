import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery as render, stubApi } from '../test/render.tsx';
import { CorporateActionsBadge } from './CorporateActionsBadge.tsx';

const check = (disagreements: number) => ({
  body: { symbol: 'NVDA', start: '2016-01-01', end: '2026-11-27', rows: [], other: [],
          disagreements },
}); // prettier-ignore

describe('CorporateActionsBadge', () => {
  it('warns of a disagreement and opens the Data quality tab', async () => {
    const user = userEvent.setup();
    stubApi({ '/api/data-quality/actions': check(2) });
    render(<CorporateActionsBadge symbol="NVDA" />);
    await user.click(
      await screen.findByRole('button', {
        name: 'Alpaca and Yahoo disagree on 2 corporate actions: open Data quality',
      }),
    );
    expect(useUiStore.getState().sidebarTab).toBe('quality');
  });

  it.each([
    ['they agree', { '/api/data-quality/actions': check(0) }],
    ['there is no check', {}],
  ])('shows nothing when %s', async (_name, routes) => {
    stubApi(routes);
    render(<CorporateActionsBadge symbol="NVDA" />);
    await vi.waitFor(() => {
      expect(vi.mocked(globalThis.fetch)).toHaveBeenCalledTimes(1);
    });
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });
});
