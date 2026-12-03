import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { BACKUPS, renderWithQuery, stubApi } from '../test/render.tsx';
import { DataSettings } from './DataSettings.tsx';

afterEach(() => {
  vi.unstubAllGlobals();
});

const MADE = {
  ...BACKUPS,
  backups: [{ kind: 'app', name: 'app-20261203T120000Z.db', time: 1_796_299_200, size: 4096 }],
};

describe('DataSettings', () => {
  it('shows none yet, then the backup Back up now made', async () => {
    let posted = false;
    stubApi({
      '/api/backups': (_url, init) => {
        posted ||= init?.method === 'POST';
        return Promise.resolve(Response.json(posted ? MADE : BACKUPS));
      },
    });
    renderWithQuery(<DataSettings />);
    expect(await screen.findByText('0 backups in')).toBeInTheDocument();
    expect(screen.getAllByText('none yet')).toHaveLength(2);
    expect(screen.queryByRole('alert')).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Back up now' }));
    await waitFor(() => {
      expect(screen.getByText(/1 backup in/)).toBeInTheDocument();
    });
    expect(screen.getAllByText('none yet')).toHaveLength(1); // bars.db
  });

  it('shows the backend’s warning and the second folder', async () => {
    stubApi({
      '/api/backups': {
        body: { ...MADE, mirror: 'D:/OneDrive/ChartLab', warning: 'The last backup failed: x' },
      },
    });
    renderWithQuery(<DataSettings />);
    expect(await screen.findByRole('alert')).toHaveTextContent('The last backup failed: x');
    expect(screen.getByText('D:/OneDrive/ChartLab')).toBeInTheDocument();
  });
});
