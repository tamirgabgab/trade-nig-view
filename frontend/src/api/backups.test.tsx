import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';

import { useUiStore } from '../store/uiStore.ts';
import { BACKUPS, stubApi } from '../test/render.tsx';
import { useBackupWarning } from './backups.ts';

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>
);

describe('useBackupWarning', () => {
  it('shows the backend’s warning once, as a toast', async () => {
    const warning = 'The last backup of app.db is 3 days old';
    stubApi({ '/api/backups': { body: { ...BACKUPS, warning } } });
    renderHook(useBackupWarning, { wrapper });
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe(`${warning}. See Settings › Data.`);
    });
  });

  it('shows nothing without a warning (a new install)', async () => {
    const fetched = vi.fn(() => Promise.resolve(Response.json(BACKUPS)));
    stubApi({ '/api/backups': fetched });
    renderHook(useBackupWarning, { wrapper });
    await waitFor(() => {
      expect(fetched).toHaveBeenCalled();
    });
    expect(useUiStore.getState().toast).toBeNull();
  });
});
