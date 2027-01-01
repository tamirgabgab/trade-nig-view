import { act, screen, within } from '@testing-library/react';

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

describe('the calendar on the phone (PH3)', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-11-20T12:00:00Z') });
    localStorage.setItem('chartlab.phone', '1');
    stubApi({
      '/api/calendar': {
        body: {
          events: [event('2026-11-03', 'Past release'), event('2026-11-25', 'Next release')],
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

  it('opens on what is ahead, and a link to an event behind shows the whole month', async () => {
    renderWithQuery(<CalendarPage className={undefined} />);
    const agenda = screen.getByRole('list', { name: /agenda/ });
    expect(await within(agenda).findByText(/Next release/)).toBeInTheDocument();
    expect(screen.queryByText(/Past release/)).not.toBeInTheDocument();
    act(() => {
      useUiStore.getState().openRow({ place: 'calendar', id: '2026-11' });
    });
    expect(await screen.findByText(/Past release/)).toBeInTheDocument();
  });
});
