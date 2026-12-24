import { QueryClient } from '@tanstack/react-query';
import { waitFor } from '@testing-library/react';

import { ALERTS_KEY, parseAlerts, type Alert, type Alerts } from '../api/alerts.ts';
import { useUiStore } from '../store/uiStore.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { stubApi } from '../test/render.tsx';
import { moveAlert, movedTitle, priceRule } from './alertChanges.ts';

function alertOf(over: object = {}): Alert {
  const [alert] = parseAlerts(alertsBody(1, [], [{ ...PRICE_ALERT, ...over }])).alerts;
  if (alert === undefined) throw new Error('no alert');
  return alert;
}

const titleAt = (title: string, level: number) => {
  const alert = alertOf({ title });
  const rule = priceRule(alert);
  return rule === null ? null : movedTitle(alert, rule, level);
};

describe('movedTitle', () => {
  it.each([
    ['AAPL crossing up 200', 'AAPL crossing up 210.5'],
    ['Breakout of the 200 day line at 200.00', 'Breakout of the 200 day line at 210.5'],
    ['AAPL over 200 for a swing', 'AAPL over 210.5 for a swing'],
    ['AAPL stop 1,200', 'AAPL crossing up 210.5'], // 1200 is not its level
    ['My alert', 'AAPL crossing up 210.5'],
  ])('%s', (title, moved) => {
    expect(titleAt(title, 210.5)).toBe(moved);
  });

  it('keeps a name of its own while the level stays', () => {
    expect(titleAt('Breakout watch', 200)).toBe('Breakout watch');
  });
});

describe('moveAlert', () => {
  const setup = (answer: (body: unknown) => Response) => {
    useUiStore.setState(useUiStore.getInitialState());
    const sent: unknown[] = [];
    stubApi({
      '/api/alerts/a1': (_url, init) => {
        const body: unknown = JSON.parse(init?.body as string);
        sent.push([init?.method, body]);
        return Promise.resolve(answer(body));
      },
    });
    const client = new QueryClient();
    client.setQueryData(ALERTS_KEY, parseAlerts(alertsBody(1)));
    const level = () => {
      const alert = client.getQueryData<Alerts>(ALERTS_KEY)?.alerts[0];
      return alert === undefined ? null : priceRule(alert)?.level;
    };
    return { client, sent, level };
  };

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('saves the new level in place, says so, and Undo saves the old one', async () => {
    const { client, sent, level } = setup((body) =>
      Response.json({ ...PRICE_ALERT, ...(body as object), note: 'Already above the level' }),
    );
    moveAlert(client, alertOf(), 210.5);
    await waitFor(() => {
      expect(level()).toBe(210.5);
    });
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe(
        'Moved alert: AAPL crossing up 210.5. Already above the level',
      );
    });
    useUiStore.getState().toast?.action?.run();
    await waitFor(() => {
      expect(level()).toBe(200);
    });
    expect(sent).toEqual([
      ['PATCH', { ...alertOf().body, title: 'AAPL crossing up 210.5', rule: { ...PRICE_ALERT.rule, level: 210.5 } }], // prettier-ignore
      ['PATCH', alertOf().body],
    ]);
  });

  it('puts the line back where it was when it is not saved', async () => {
    const { client, level } = setup(() =>
      Response.json({ title: 'Not found', detail: 'No alert' }, { status: 404 }),
    );
    moveAlert(client, alertOf(), 210.5);
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toContain('The alert could not be changed');
    });
    expect(level()).toBe(200);
  });
});
