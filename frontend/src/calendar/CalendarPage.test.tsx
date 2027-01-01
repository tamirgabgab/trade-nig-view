import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { CalendarPage } from './CalendarPage.tsx';

const event = (date: string, title: string) => ({
  date,
  kind: 'us_macro',
  title,
  symbol: null,
  market: 'US',
  source: 'Sample',
  estimated: false,
  detail: '',
});

describe('the calendar on the phone (PH3, PH4)', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-11-20T12:00:00Z') });
    localStorage.setItem('chartlab.phone', '1');
    stubApi({
      '/api/calendar': {
        body: {
          events: [
            event('2026-10-09', 'Older release'),
            event('2026-11-18', 'Past release'),
            event('2026-11-25', 'Next release'),
          ],
          known: {},
          pending: [],
        },
      },
      '/api/watchlists': { body: { watchlists: [] } },
    });
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('opens on what was, the newest first, what is ahead a tap away; a link shows its month', async () => {
    renderWithQuery(<CalendarPage className={undefined} />);
    const was = screen.getByRole('list', { name: 'What was' });
    expect(await within(was).findByText(/Past release/)).toBeInTheDocument();
    expect(within(was).getAllByRole('heading')[0]).toHaveTextContent('18/11/2026');
    expect(screen.queryByText(/Next release/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('radio', { name: 'Ahead' }));
    const ahead = screen.getByRole('list', { name: 'What is ahead' });
    expect(within(ahead).getByText(/Next release/)).toBeInTheDocument();
    expect(screen.queryByText(/Past release/)).not.toBeInTheDocument();
    act(() => {
      useUiStore.getState().openRow({ place: 'calendar', id: '2026-11' });
    });
    expect(await screen.findByText(/Past release/)).toBeInTheDocument();
  });
});
