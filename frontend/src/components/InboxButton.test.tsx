import { fireEvent, screen, waitFor, within } from '@testing-library/react';

import { useChartStore } from '../store/chartStore.ts';
import { keepToasts, useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { goToLink } from './goToLink.ts';
import { InboxButton } from './InboxButton.tsx';

const MESSAGES = [
  {
    id: 2,
    created: 1_767_571_260,
    kind: 'alert',
    title: 'AAPL crossed 200',
    body: '',
    link: { symbol: 'AAPL', view: null, tab: null, settings: null },
    read: false,
  },
  {
    id: 1,
    created: 1_767_571_200,
    kind: 'backup',
    title: 'The backup of app.db failed: disk full',
    body: '',
    link: { settings: 'storage' },
    read: true,
  },
];

function stub(sent: { path: string; body: unknown }[]) {
  stubApi({
    '/api/inbox': { body: { messages: MESSAGES, unread: 1, more: false } },
    '/api/inbox/read': (url, init) => {
      sent.push({ path: url.pathname, body: JSON.parse(init?.body as string) });
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
}

test('a message goes to the tab of its view, and without one to the side panel’s tab (RM4)', () => {
  goToLink({ view: 'portfolio', tab: 'risk' });
  expect(useUiStore.getState()).toMatchObject({
    view: 'portfolio',
    pageTabs: { portfolio: 'risk' },
  });
  goToLink({ symbol: 'AAPL', tab: 'alerts' });
  expect(useUiStore.getState()).toMatchObject({ view: 'chart', sidebarTab: 'alerts' });
  useUiStore.setState(useUiStore.getInitialState());
});

describe('InboxButton (UT4)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    useUiStore.setState(useUiStore.getInitialState());
  });

  it('shows the unread count, lists the messages and goes where one happened', async () => {
    const sent: { path: string; body: unknown }[] = [];
    stub(sent);
    renderWithQuery(<InboxButton />);
    const bell = await screen.findByRole('button', { name: 'Notifications, 1 unread' });
    fireEvent.click(bell);
    const box = screen.getByRole('dialog', { name: 'Notifications' });
    const [alert, backup, ...rest] = within(box).getAllByRole('listitem');
    if (alert === undefined || backup === undefined) throw new Error('two messages expected');
    expect(rest).toHaveLength(0);
    expect(alert).toHaveTextContent('Alert · AAPL');
    expect(within(alert).getByLabelText('Unread')).toBeInTheDocument();
    expect(within(backup).queryByLabelText('Unread')).toBeNull();

    fireEvent.click(within(alert).getByRole('button'));
    await waitFor(() => {
      expect(sent).toEqual([{ path: '/api/inbox/read', body: { ids: [2] } }]);
    });
    expect(useChartStore.getState().symbol).toBe('AAPL');
    expect(useUiStore.getState().view).toBe('chart');
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('asks for one kind’s own list when older messages are kept, and says they are (WV6)', async () => {
    const older = { ...MESSAGES[1], id: 0, title: 'An older failure' };
    stubApi({
      '/api/inbox': (url) =>
        Promise.resolve(
          Response.json(
            url.searchParams.get('kind') === 'backup'
              ? { messages: [MESSAGES[1], older], unread: 2, more: false }
              : { messages: MESSAGES, unread: 2, more: true },
          ),
        ),
    });
    renderWithQuery(<InboxButton />);
    fireEvent.click(await screen.findByRole('button', { name: 'Notifications, 2 unread' }));
    expect(screen.getByText(/^Only the newest are listed/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Show'), { target: { value: 'backup' } });
    expect(screen.getByText('The backup of app.db failed: disk full')).toBeInTheDocument();
    expect(await screen.findByText('An older failure')).toBeInTheDocument();
    expect(screen.queryByText(/^Only the newest are listed/)).toBeNull();
  });

  it('filters by kind, marks all read and opens a Settings section', async () => {
    const sent: { path: string; body: unknown }[] = [];
    stub(sent);
    renderWithQuery(<InboxButton />);
    fireEvent.click(await screen.findByRole('button', { name: 'Notifications, 1 unread' }));
    fireEvent.change(screen.getByLabelText('Show'), { target: { value: 'watcher' } });
    expect(screen.getByText('No watcher notifications.')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Show'), { target: { value: 'backup' } });
    fireEvent.click(screen.getByRole('button', { name: 'Mark all read' }));
    await waitFor(() => {
      expect(sent).toEqual([{ path: '/api/inbox/read', body: { ids: null } }]);
    });
    fireEvent.click(screen.getByText('The backup of app.db failed: disk full'));
    expect(useUiStore.getState().modal).toBe('settings');
    expect(useUiStore.getState().settingsSection).toBe('storage');
  });
});

describe('the toasts the centre keeps (UT4)', () => {
  afterEach(() => {
    keepToasts(null);
  });

  it('keeps failures and toasts with Undo or Show, not plain ones', () => {
    const kept: string[] = [];
    keepToasts((title, view) => kept.push(`${view}: ${title}`));
    const ui = useUiStore.getState();
    ui.showToast('Copied');
    ui.showToast('Deleted alert', () => undefined);
    ui.showAction('Backtest done', 'Show', () => undefined);
    ui.showError('Could not save the layout');
    expect(kept).toEqual([
      'chart: Deleted alert',
      'chart: Backtest done',
      'chart: Could not save the layout',
    ]);
    expect(useUiStore.getState().toast?.message).toBe('Could not save the layout');
  });
});
