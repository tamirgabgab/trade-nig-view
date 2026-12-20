import { screen, within } from '@testing-library/react';

import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { SeasonalitySection } from './SeasonalitySection.tsx';

const cell = (label: string, extra: object = {}) => ({
  label,
  n: 250,
  mean: 0.0004,
  positive: 0.53,
  ci_low: -0.001,
  ci_high: 0.0018,
  p: 0.2,
  p_holm: 1,
  ...extra,
});

const BODY = {
  symbol: 'AAPL',
  returns: 'log',
  first: '2016-02-01',
  last: '2026-11-30',
  months: [cell('Jan', { mean: 0.0021, p: 0.001, p_holm: 0.012 }), cell('Feb')],
  weekdays: [cell('Mon', { n: 25, ci_low: null, ci_high: null, p: null, p_holm: null })],
  turn: [cell('Turn of month'), cell('Rest of month', { p: null, p_holm: null })],
  min_n: 30,
  turn_days: 3,
  alpha: 0.05,
};

let asked: URL | null = null;

beforeEach(() => {
  asked = null;
  stubApi({
    '/api/seasonality': (url) => {
      asked = url;
      return Promise.resolve(new Response(JSON.stringify(BODY), { status: 200 }));
    },
  });
  useChartStore.setState({ symbol: 'AAPL', adjusted: true });
  useReplayStore.setState({ mode: 'off' });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('SeasonalitySection (SA1)', () => {
  it('shows the three cuts, marks a cell under Holm 0.05 and dashes what is not there', async () => {
    renderWithQuery(<SeasonalitySection returns="simple" />);
    const months = await screen.findByRole('table', { name: 'Month' });
    const jan = within(months).getByRole('row', { name: /Jan/ });
    expect(jan).toHaveTextContent('Jan0.21%53.00%250−0.10% to 0.18%0.012');
    expect(jan.className).toMatch(/significant/);
    // A statistic's 3 decimals are the rule's exception, marked for the 2-digit check (ADR 0105).
    expect(within(jan).getByText('0.012')).toHaveAttribute('data-digits');
    expect(screen.getByText('0.050')).toHaveAttribute('data-digits');
    expect(within(months).getByRole('row', { name: /Feb/ }).className).not.toMatch(/significant/);
    const mon = within(screen.getByRole('table', { name: 'Weekday' })).getByRole('row', {
      name: /Mon/,
    });
    expect(mon).toHaveTextContent('Mon0.04%53.00%25——');
    expect(screen.getByRole('table', { name: 'Turn of month' })).toHaveTextContent('Rest of month');
    expect(screen.getByText(/01\/02\/2016 → 30\/11\/2026/)).toBeInTheDocument();
    expect(asked?.searchParams.get('returns')).toBe('simple');
    expect(asked?.searchParams.get('adjusted')).toBe('true');
    expect(asked?.searchParams.has('origin')).toBe(false);
    // Settings › Quant's (DEF13), sent and read back from the response.
    expect(asked?.searchParams.get('min_n')).toBe('30');
    expect(asked?.searchParams.get('turn_days')).toBe('3');
    expect(asked?.searchParams.get('alpha')).toBe('0.05');
    expect(screen.getByText(/from 30 days; marked where Holm/)).toBeInTheDocument();
  });

  it('marks from the level the response echoes (DEF13)', async () => {
    stubApi({
      '/api/seasonality': () =>
        Promise.resolve(new Response(JSON.stringify({ ...BODY, alpha: 0.01 }), { status: 200 })),
    });
    renderWithQuery(<SeasonalitySection returns="log" />);
    const months = await screen.findByRole('table', { name: 'Month' });
    expect(within(months).getByRole('row', { name: /Jan/ }).className).not.toMatch(/significant/);
  });

  it('stops at the replay cursor', async () => {
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: '2024-01-10' });
    renderWithQuery(<SeasonalitySection returns="log" />);
    await screen.findByRole('table', { name: 'Month' });
    expect(asked?.searchParams.get('origin')).toBe('1704844800');
  });
});
