import { act, screen } from '@testing-library/react';

import { renderWithQuery } from '../test/render.tsx';

import { GENERAL_DEFAULTS } from '../store/generalSettings.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { RemoveConfirm } from './RemoveConfirm.tsx';

beforeEach(() => {
  useIndicatorStore.setState(useIndicatorStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
  useIndicatorStore.getState().add('rsi', { length: 14 });
});

afterEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

describe('RemoveConfirm', () => {
  it('asks before a bulk removal (today’s default)', () => {
    renderWithQuery(<RemoveConfirm views={[]} />);
    act(() => {
      useUiStore.getState().openModal('removeIndicators');
    });
    expect(screen.getByRole('alertdialog')).toBeInTheDocument();
    expect(useIndicatorStore.getState().instances).toHaveLength(1);
  });

  it('under Ask before: Never, removes at once with Undo (DEF3)', () => {
    useSettingsStore.setState({ general: { ...GENERAL_DEFAULTS, confirm: 'never' } });
    renderWithQuery(<RemoveConfirm views={[]} />);
    act(() => {
      useUiStore.getState().openModal('removeIndicators');
    });
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument();
    expect(useIndicatorStore.getState().instances).toHaveLength(0);
    expect(useUiStore.getState().modal).toBeNull();
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    expect(useIndicatorStore.getState().instances).toHaveLength(1);
  });
});
