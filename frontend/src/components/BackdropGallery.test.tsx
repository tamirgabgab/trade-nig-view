import { fireEvent, render, screen, within } from '@testing-library/react';

import { BACKDROPS, useSettingsStore } from '../store/settingsStore.ts';
import { BackdropGallery } from './BackdropGallery.tsx';

beforeEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

describe('Settings › Appearance › Chart background (ER2)', () => {
  it('offers every background once, as a tile, and a click applies it', () => {
    render(<BackdropGallery />);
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
});
