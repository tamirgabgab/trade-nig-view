import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { AlertMyPlan } from './AlertMyPlan.tsx';

const sent: unknown[] = [];

beforeEach(() => {
  sent.length = 0;
  useUiStore.setState(useUiStore.getInitialState());
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubPlan(answer: () => Promise<Response>) {
  stubApi({
    '/api/alerts/plan': (_url, init) => {
      sent.push(JSON.parse(init?.body as string));
      return answer();
    },
  });
}

describe('AlertMyPlan', () => {
  it('sends the drawing’s stop, target and flat-by in one call, its side from the drawing', async () => {
    stubPlan(() =>
      jsonResponse({ alerts: [], day: '2026-11-20', notes: ['Already below the level.'] }, 201),
    );
    const user = userEvent.setup();
    renderWithQuery(
      <AlertMyPlan
        symbol="AAPL"
        entry={{ time: '2026-11-20', price: 100 }}
        target={{ time: '2026-11-21', price: 90 }}
        stop={{ time: '2026-11-20', price: 105.5 }}
        decimals={2}
      />,
    );
    await user.click(screen.getByRole('button', { name: 'Alert my plan' }));
    expect(sent).toEqual([
      {
        symbol: 'AAPL',
        side: 'short',
        stop: 105.5,
        target: 90,
        entry_time: Date.UTC(2026, 10, 20) / 1000,
        flat_by: 'close',
        flat_by_time: '15:55',
        lead_min: 5,
        stop_text: '105.50',
        target_text: '90.00',
      },
    ]);
    expect(useUiStore.getState().toast?.message).toBe(
      'Alerts set for 2026-11-20: the stop, the target and flat-by. Already below the level.',
    );
  });

  it('says why when the three do not fit', async () => {
    stubPlan(() =>
      jsonResponse(
        { title: 'Too many', status: 422, detail: 'At most 100 alerts (99 set): delete 2 first' },
        422,
      ),
    );
    const user = userEvent.setup();
    renderWithQuery(
      <AlertMyPlan
        symbol="AAPL"
        entry={{ time: 1_795_700_000, price: 100 }}
        target={{ time: 1_795_703_000, price: 110 }}
        stop={{ time: 1_795_700_000, price: 95 }}
        decimals={2}
      />,
    );
    await user.click(screen.getByRole('button', { name: 'Alert my plan' }));
    expect(useUiStore.getState().toast?.message).toMatch(
      /^The plan's alerts were not set: .*delete 2 first/,
    );
  });
});
