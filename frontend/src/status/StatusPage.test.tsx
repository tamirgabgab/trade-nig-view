import { fireEvent, screen, within } from '@testing-library/react';

import type { ServiceRow } from '../api/status.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubFetchJson } from '../test/render.tsx';
import { StatusPage } from './StatusPage.tsx';

const NOW = 1_798_640_000;
const row = (patch: Partial<ServiceRow>): ServiceRow => ({
  id: 'news',
  name: 'News',
  about: 'Reads the newest headlines',
  always: true,
  state: 'working',
  detail: '',
  last: NOW - 60,
  next: null,
  error: null,
  help: null,
  since: null,
  ...patch,
});

const show = (services: ServiceRow[]) => {
  const attention = services.filter((s) => ['late', 'failed'].includes(s.state)).length;
  stubFetchJson(200, { checked: NOW, attention, services });
  useUiStore.setState({ view: 'status', modal: null });
  renderWithQuery(<StatusPage className={undefined} />);
};

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.removeItem('chartlab.phone');
  useUiStore.setState({ view: 'chart', modal: null });
});

it('puts what needs attention first, with why, what to do and where', async () => {
  show([
    row({}),
    row({
      id: 'backups',
      name: 'Backups',
      state: 'failed',
      error: 'disk full',
      help: 'Check that the folder has room',
      since: NOW - 7200,
    }),
    row({ id: 'runs', name: 'Long runs', always: false, state: 'waiting', last: null }),
  ]);
  expect(await screen.findByText(/^1 service needs attention\./)).toBeInTheDocument();
  const groups = screen.getAllByRole('group').map((g) => g.querySelector('h2')?.textContent);
  expect(groups).toEqual(['Needs attention', 'All the time', 'When asked for']);
  const bad = within(screen.getByRole('group', { name: 'Needs attention' }));
  expect(bad.getByText('Not working')).toBeInTheDocument();
  expect(bad.getByText('disk full')).toBeInTheDocument();
  expect(bad.getByText('Check that the folder has room')).toBeInTheDocument();
  fireEvent.click(bad.getByRole('button', { name: 'Open Settings › Storage' }));
  expect(useUiStore.getState()).toMatchObject({ modal: 'settings', settingsSection: 'storage' });
  // A run has no place of its own.
  const asked = within(screen.getByRole('group', { name: 'When asked for' }));
  expect(asked.queryByRole('button')).toBeNull();
});

it('says that all is well, and when a service does next', async () => {
  show([row({ next: NOW + 300 }), row({ id: 'halts', name: 'Trading halts', next: NOW - 5 })]);
  expect(await screen.findByText(/^Every background service works/)).toBeInTheDocument();
  expect(screen.queryByRole('group', { name: 'Needs attention' })).toBeNull();
  expect(screen.getByText(/^Next \d\d\/\d\d\/\d{4} \d\d:\d\d$/)).toBeInTheDocument();
  expect(screen.getByText('Next soon')).toBeInTheDocument();
});

it('on the phone leads only to what the phone has (PH2)', async () => {
  localStorage.setItem('chartlab.phone', '1');
  show([
    row({}),
    row({ id: 'calendar', name: 'Calendar' }),
    row({ id: 'backups', name: 'Backups' }),
  ]);
  const links = await screen.findAllByRole('button', { name: /^Open (?!its guide)/ });
  expect(links.map((b) => b.textContent)).toEqual(['Open calendar']);
});
