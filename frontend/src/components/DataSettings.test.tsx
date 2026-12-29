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

  it('says when the second folder can be read, and how to encrypt it (DH1)', async () => {
    stubApi({ '/api/backups': { body: { ...MADE, mirror: 'D:/x', plain: 1 } } });
    renderWithQuery(<DataSettings />);
    expect(await screen.findByText(/, not encrypted/)).toBeInTheDocument();
    expect(screen.getByText(/Anyone who opens the second folder/)).toHaveTextContent(
      'backup-password.ps1',
    );
    expect(screen.queryByRole('button', { name: 'Encrypt the old copies' })).toBeNull();
  });

  it('does not call encrypted copies readable when the password is gone (DH1)', async () => {
    const warning = 'The second copy, to D:/x, has stopped: the copies there are encrypted';
    stubApi({ '/api/backups': { body: { ...MADE, mirror: 'D:/x', sealed: 4, warning } } });
    renderWithQuery(<DataSettings />);
    expect(await screen.findByRole('alert')).toHaveTextContent('has stopped');
    expect(screen.getByText(/, encrypted/)).toBeInTheDocument();
    expect(screen.queryByText(/Anyone who opens/)).toBeNull();
  });

  it('encrypts the old copies on a click, and says which one was not (DH1)', async () => {
    let tries = 0;
    stubApi({
      '/api/backups': () =>
        Promise.resolve(
          Response.json({ ...MADE, mirror: 'D:/x', encrypts: true, plain: tries === 0 ? 3 : 1 }),
        ),
      '/api/backups/seal': () => {
        tries += 1;
        return Promise.resolve(
          tries === 1
            ? Response.json(
                { title: 'x', status: 409, detail: 'app-1.db was not encrypted', code: 'c' },
                { status: 409 },
              )
            : Response.json({ ...MADE, mirror: 'D:/x', encrypts: true, plain: 0 }),
        );
      },
    });
    renderWithQuery(<DataSettings />);
    expect(await screen.findByText(/^3 older copies/)).toBeInTheDocument();
    const button = screen.getByRole('button', { name: 'Encrypt the old copies' });
    await userEvent.click(button);
    expect(await screen.findByRole('alert')).toHaveTextContent('app-1.db was not encrypted');
    expect(await screen.findByText(/^An older copy/)).toBeInTheDocument();
    await userEvent.click(button);
    await waitFor(() => {
      expect(screen.queryByText(/older cop/)).toBeNull();
    });
    expect(screen.getByText(/, encrypted/)).toBeInTheDocument();
  });
});
