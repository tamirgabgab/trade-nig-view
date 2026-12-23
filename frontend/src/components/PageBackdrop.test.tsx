import { act, screen } from '@testing-library/react';

import { useSettingsStore, type Backdrop } from '../store/settingsStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { PageBackdrop } from './PageBackdrop.tsx';

beforeEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

const layer = () => screen.queryByTestId('page-backdrop');

describe("a page's background (ER6)", () => {
  it('lies under the page only when Settings asks, and keeps the page mounted', () => {
    useSettingsStore.setState({ backdrop: 'dots' });
    renderWithQuery(
      <PageBackdrop>
        <input aria-label="Kept" defaultValue="typed" />
      </PageBackdrop>,
    );
    expect(layer()).toBeNull();
    const field = screen.getByRole('textbox', { name: 'Kept' });
    act(() => {
      useSettingsStore.setState({ pageBackdrop: true });
    });
    expect(layer()).toHaveAttribute('data-backdrop', 'dots');
    expect(screen.getByRole('textbox', { name: 'Kept' })).toBe(field);
  });

  it('leaves the theme colour, the chart-bound and the moving ones on the chart', () => {
    const kinds: Backdrop[] = ['solid', 'ghost', 'regime', 'ticker', 'candles', 'aurora'];
    for (const backdrop of kinds) {
      useSettingsStore.setState({ pageBackdrop: true, backdrop });
      const { unmount } = renderWithQuery(<PageBackdrop>Body</PageBackdrop>);
      expect(layer(), backdrop).toBeNull();
      unmount();
    }
  });

  it('draws the image at 6 % at most, whatever its dim', () => {
    for (const [imageDim, opacity] of [
      [0.7, 0.2],
      [0.85, 0.4],
      [0.95, 0.5],
    ] as const) {
      useSettingsStore.setState({ pageBackdrop: true, backdrop: 'image', imageDim });
      const { unmount } = renderWithQuery(<PageBackdrop>Body</PageBackdrop>);
      expect(Number(layer()?.style.opacity)).toBeCloseTo(opacity, 9);
      unmount();
    }
  });
});
