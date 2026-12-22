import { fireEvent, render, screen, within } from '@testing-library/react';

import { BACKDROPS, useSettingsStore } from '../store/settingsStore.ts';
import { BackdropGallery } from './BackdropGallery.tsx';

/** The gallery as Settings › Appearance has it. */
function SettingsGallery() {
  const backdrop = useSettingsStore((s) => s.backdrop);
  return (
    <BackdropGallery
      value={backdrop}
      onChange={(b) => {
        if (b !== null) useSettingsStore.getState().set({ backdrop: b });
      }}
    />
  );
}

beforeEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

describe('Settings › Appearance › Chart background (ER2)', () => {
  it('offers every background once, as a tile, and a click applies it', () => {
    render(<SettingsGallery />);
    const gallery = screen.getByRole('group', { name: 'Chart background' });
    const tiles = within(gallery).getAllByRole('radio');
    expect(tiles).toHaveLength(BACKDROPS.length);
    expect(new Set(tiles.map((t) => t.closest('label')?.textContent)).size).toBe(BACKDROPS.length);
    expect(within(gallery).getByRole('radio', { name: 'Solid' })).toBeChecked();

    fireEvent.click(within(gallery).getByRole('radio', { name: 'Blueprint' }));
    expect(useSettingsStore.getState().backdrop).toBe('blueprint');
    expect(within(gallery).getByRole('radio', { name: 'Blueprint' })).toBeChecked();
    fireEvent.click(within(gallery).getByRole('radio', { name: 'Regime' }));
    expect(useSettingsStore.getState().backdrop).toBe('regime');
  });

  it("one chart's gallery starts with As in Settings, checked while the chart has none (ER5)", () => {
    const picks: (string | null)[] = [];
    const { rerender } = render(
      <BackdropGallery value={null} inherited="topo" onChange={(b) => picks.push(b)} />,
    );
    const gallery = screen.getByRole('group', { name: 'Chart background' });
    expect(within(gallery).getAllByRole('radio')).toHaveLength(BACKDROPS.length + 1);
    expect(within(gallery).getByRole('radio', { name: 'As in Settings' })).toBeChecked();
    fireEvent.click(within(gallery).getByRole('radio', { name: 'Dots' }));
    rerender(<BackdropGallery value="dots" inherited="topo" onChange={(b) => picks.push(b)} />);
    fireEvent.click(within(gallery).getByRole('radio', { name: 'As in Settings' }));
    expect(picks).toEqual(['dots', null]);
  });
});
