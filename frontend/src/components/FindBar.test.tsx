import { act, screen, waitFor, within } from '@testing-library/react';
import type { QueryClient } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';

import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useFindStore } from '../store/findStore.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { usePracticeStore } from '../store/practiceStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { engines, liveEngine } from '../test/fakeChartEngine.ts';
import {
  barsBody,
  jsonResponse,
  QUOTES,
  renderWithQuery,
  stubApi,
  SYMBOLS,
} from '../test/render.tsx';
import { ChartWorkspace } from './ChartWorkspace.tsx';
import { countTo } from './useFind.ts';

vi.mock('../chart/ChartEngine.ts', () => import('../test/fakeChartEngine.ts'));

const DAYS = Array.from({ length: 12 }, (_, i) => `2026-11-${String(i + 2).padStart(2, '0')}`);
const BARS = DAYS.map((time) => ({ time, open: 1, high: 2, low: 1, close: 2, volume: 1 }));
/** The third, the sixth and the eleventh bars. */
const TIMES = ['2026-11-04', '2026-11-07', '2026-11-12'];
const WATCHER = {
  ...PRICE_ALERT,
  id: 'w1',
  title: 'Dip',
  rule: { kind: 'watcher', interval: '1D', filters: { groups: [] } },
};

interface Asked {
  symbol: string;
  of: Record<string, unknown>;
}
let asked: Asked[] = [];
let client: QueryClient;

function stub(times: () => unknown = () => TIMES, alerts: unknown[] = [WATCHER]) {
  asked = [];
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/bars': () => jsonResponse(barsBody('AAPL', '1D', BARS)),
    '/api/alerts': { body: alertsBody(1, [], alerts) },
    '/api/lanes': { status: 422, body: { detail: 'none' } },
    '/api/expressions/check': (_url, init) => {
      const { text } = JSON.parse(init?.body as string) as { text: string };
      return jsonResponse(
        text.endsWith('>')
          ? { ok: false, column: text.length + 1, message: 'expected a value' }
          : { ok: true, text, kind: text.includes('>') ? 'bool' : 'number', lookback: 1 },
      );
    },
    '/api/occurrences': async (_url, init) => {
      asked.push(JSON.parse(init?.body as string) as Asked);
      const time = await times();
      return time instanceof Error
        ? jsonResponse({ detail: time.message }, 422)
        : jsonResponse({ time, bars: 12, extended: false });
    },
  });
}

/** The chart with the find bar open. */
async function find(watcher = false) {
  ({ client } = renderWithQuery(<ChartWorkspace loaded />));
  await waitFor(() => {
    expect(liveEngine().calls.at(-1)?.bars).toHaveLength(12);
  });
  act(() => {
    useFindStore.getState().show(watcher);
  });
  return screen.getByRole('search', { name: 'Find on the chart' });
}

const replayFrom = (day: string) => {
  act(() => {
    useReplayStore.getState().start('AAPL');
    useReplayStore.getState().setCursor(day, true);
  });
};
const status = (bar: HTMLElement) => within(bar).getByRole('status');
const cursor = () => useReplayStore.getState().cursor;

beforeEach(() => {
  engines.length = 0;
  localStorage.clear();
  for (const store of [useChartStore, useFindStore, useLaneStore, usePracticeStore])
    (store.setState as (s: unknown) => void)(store.getInitialState());
  useReplayStore.setState(useReplayStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

it('counts the bars on or before one', () => {
  expect(countTo([], '2026-11-04')).toBe(0);
  expect(TIMES.map((t) => countTo(TIMES, t))).toEqual([1, 2, 3]);
  expect(countTo(TIMES, '2026-11-03')).toBe(0);
  expect(countTo(TIMES, '2026-12-01')).toBe(3);
  expect(countTo([60, 120, 180], 150)).toBe(2);
});

describe('Find on the chart (WV1)', () => {
  it('goes to the newest first, then back and forth, and tints the bars', async () => {
    stub();
    const user = userEvent.setup();
    const bar = await find();
    expect(within(bar).getByLabelText('Condition to find')).toHaveFocus();
    await user.keyboard('close > 1{Enter}'); // before the answer is in: it goes once it is
    await waitFor(() => {
      expect(status(bar)).toHaveTextContent('3 of 3 · 12/11/2026');
    });
    expect(asked).toHaveLength(1); // the text once it had settled
    expect(asked[0]).toMatchObject({
      symbol: 'AAPL',
      of: { kind: 'expression', text: 'close > 1', interval: '1D', adjusted: true },
    });
    expect(liveEngine().shownBar).toBe(10);
    expect(liveEngine().found).toEqual({ bars: [2, 5, 10], at: 10 });
    const next = within(bar).getByRole('button', { name: 'Next one' });
    expect(next).toHaveAttribute('aria-disabled', 'true');
    await user.click(next); // there is no later one: it stays
    await user.keyboard('{Shift>}{Enter}{/Shift}'); // on the button: its own click
    expect(status(bar)).toHaveTextContent('3 of 3');
    await user.click(within(bar).getByLabelText('Condition to find'));
    await user.keyboard('{Shift>}{Enter}{Enter}{/Shift}');
    expect(status(bar)).toHaveTextContent('1 of 3 · 04/11/2026');
    expect(liveEngine().found.at).toBe(2);
    expect(within(bar).getByRole('button', { name: 'Previous one' })).toHaveAttribute(
      'aria-disabled',
      'true',
    );

    // Another condition starts over; a wrong one asks for nothing.
    await user.type(within(bar).getByLabelText('Condition to find'), '0');
    await waitFor(() => {
      expect(status(bar)).toHaveTextContent('3 found');
    });
    await user.type(within(bar).getByLabelText('Condition to find'), ' >');
    await waitFor(() => {
      expect(bar).toHaveTextContent('Column 13: expected a value');
    });
    expect(status(bar)).toHaveTextContent('');
    expect(liveEngine().found.bars).toEqual([]);
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('search')).not.toBeInTheDocument();
  });

  it('says so when it never became true, or cannot be looked for', async () => {
    let answer: unknown = [];
    stub(() => answer);
    const user = userEvent.setup();
    const bar = await find();
    await user.keyboard('close > 9');
    await waitFor(() => {
      expect(status(bar)).toHaveTextContent('None on 12 bars');
    });
    answer = new Error('No bars of this symbol are loaded yet');
    await user.keyboard('9');
    await waitFor(() => {
      expect(status(bar)).toHaveTextContent('No bars of this symbol are loaded yet');
    });
  });

  it('looks for the firings of the watcher open in the Logic analyzer', async () => {
    stub();
    useLaneStore.getState().open({ kind: 'watcher', alertId: 'w1' });
    const user = userEvent.setup();
    const bar = await find(true);
    await waitFor(() => {
      expect(status(bar)).toHaveTextContent('3 found');
    });
    expect(asked.at(-1)?.of).toEqual({ kind: 'watcher', alert_id: 'w1' });
    await user.keyboard('{Enter}{Enter}'); // it has no field: the way back has the focus
    expect(status(bar)).toHaveTextContent('2 of 3 · 07/11/2026');
    expect(within(bar).queryByLabelText('Condition to find')).not.toBeInTheDocument();
    await user.click(within(bar).getByRole('radio', { name: 'Expression' }));
    expect(within(bar).getByLabelText('Condition to find')).toBeInTheDocument();
    expect(status(bar)).toHaveTextContent('');
    await user.click(within(bar).getByRole('radio', { name: 'Firings of Dip' }));
    expect(status(bar)).toHaveTextContent('2 of 3');
    act(() => {
      useLaneStore.getState().open(null); // its analyzer closed: back to the expression
    });
    expect(within(bar).getByLabelText('Condition to find')).toBeInTheDocument();
  });

  it('a watcher deleted meanwhile leaves the expression to look for', async () => {
    stub();
    useLaneStore.getState().open({ kind: 'watcher', alertId: 'w1' });
    const user = userEvent.setup();
    const bar = await find(true);
    await waitFor(() => {
      expect(status(bar)).toHaveTextContent('3 found');
    });
    stub(undefined, []);
    await act(() => client.invalidateQueries({ queryKey: ['alerts'] }));
    await user.type(await within(bar).findByLabelText('Condition to find'), 'close > 1');
    await waitFor(() => {
      expect(asked.at(-1)?.of).toMatchObject({ kind: 'expression', text: 'close > 1' });
      expect(status(bar)).toHaveTextContent('3 found');
    });
  });

  it('a watcher of other bars says which it reads', async () => {
    stub(undefined, [{ ...WATCHER, rule: { ...WATCHER.rule, interval: '1h' } }]);
    useLaneStore.getState().open({ kind: 'watcher', alertId: 'w1' });
    const bar = await find(true);
    await waitFor(() => {
      expect(status(bar)).toHaveTextContent('It reads 1h bars; this chart shows 1D');
    });
    expect(asked).toEqual([]);
  });
});

describe('a replay until a condition (WV1)', () => {
  const settled = async (bar: HTMLElement, text: string) => {
    await waitFor(() => {
      expect(status(bar)).toHaveTextContent(text);
    });
  };

  it('Play pauses on the bar it becomes true on, and goes on from there', async () => {
    stub();
    useFindStore.setState({ text: 'close > 1' });
    useReplayStore.setState({ speed: 10 });
    const bar = await find();
    replayFrom('2026-11-05');
    await settled(bar, '1 so far');
    act(() => {
      useReplayStore.getState().setPlaying(true);
    });
    await waitFor(() => {
      expect(useReplayStore.getState().playing).toBe(false);
    });
    expect(cursor()).toBe('2026-11-07');
    expect(status(bar)).toHaveTextContent('2 of 2 so far · 07/11/2026');
    expect(useUiStore.getState().toast?.message).toBe('Paused: the condition became true');
    act(() => {
      useReplayStore.getState().setPlaying(true); // it stands on one: it leaves it
    });
    await waitFor(() => {
      expect(cursor()).toBe('2026-11-12');
    });
    expect(useReplayStore.getState().playing).toBe(false);
  });

  it('Play brings the bar it pauses on into view, though the chart was scrolled back (WV9)', async () => {
    stub();
    useFindStore.setState({ text: 'close > 1' });
    const bar = await find();
    replayFrom('2026-11-06');
    await settled(bar, '1 so far');
    act(() => {
      liveEngine().scrollTo({ from: 0, to: 2 });
      useReplayStore.setState({ speed: 10, playing: true });
    });
    const before = liveEngine().scrolledToLatest;
    await waitFor(() => {
      expect(cursor()).toBe('2026-11-07');
    });
    await waitFor(() => {
      expect(liveEngine().scrolledToLatest).toBe(before + 1);
    });
    expect(useReplayStore.getState().playing).toBe(false);
  });

  it('takes the focus when it is called, not when the chart is come back to (WV9)', async () => {
    stub();
    await find();
    const field = () => screen.getByRole('textbox', { name: 'Condition to find' });
    expect(field()).toHaveFocus();
    act(() => {
      field().blur();
      useUiStore.getState().setView('planner');
    });
    expect(screen.queryByRole('search')).toBeNull();
    act(() => {
      useUiStore.getState().setView('chart');
    });
    expect(field()).not.toHaveFocus();
    act(() => {
      useFindStore.getState().show();
    });
    expect(field()).toHaveFocus();
  });

  it('Play waits for the answer, and does not run when there is none to stop at', async () => {
    let answer: (times: unknown) => void = () => undefined;
    stub(
      () =>
        new Promise((resolve) => {
          answer = resolve;
        }),
    );
    useFindStore.setState({ text: 'close > 1' });
    useReplayStore.setState({ speed: 10 });
    const bar = await find();
    replayFrom('2026-11-05');
    act(() => {
      useReplayStore.getState().setPlaying(true);
    });
    await waitFor(() => {
      expect(asked).toHaveLength(1);
    });
    // three bars at this speed
    await act(() => new Promise((resolve) => setTimeout(resolve, 350)));
    expect(cursor()).toBe('2026-11-05');
    expect(status(bar)).toHaveTextContent('Looking…');
    act(() => {
      answer(new Error('No bars'));
    });
    await waitFor(() => {
      expect(useReplayStore.getState().playing).toBe(false);
    });
    expect(cursor()).toBe('2026-11-05');
    expect(useUiStore.getState().toast?.message).toBe('Paused, nothing to stop at: No bars');
  });

  it.each([
    ['a mistake', 'close >', 'Column 8: expected a value'],
    ['a number', 'close', 'A number is not true or false: compare it (e.g. > 0)'],
  ])('Play does not run past %s in the condition', async (_name, text, why) => {
    stub();
    useFindStore.setState({ text });
    useReplayStore.setState({ speed: 10 });
    const bar = await find();
    replayFrom('2026-11-05');
    await waitFor(() => {
      expect(bar).toHaveTextContent(why);
    });
    expect(status(bar)).toHaveTextContent(''); // the field says it: once is enough
    act(() => {
      useReplayStore.getState().setPlaying(true);
    });
    await waitFor(() => {
      expect(useReplayStore.getState().playing).toBe(false);
    });
    expect(cursor()).toBe('2026-11-05');
    expect(useUiStore.getState().toast?.message).toBe(`Paused, nothing to stop at: ${why}`);
  });

  it('Play waits while the chart loads other bars', async () => {
    stub();
    useFindStore.setState({ text: 'close > 1' });
    useReplayStore.setState({ speed: 10 });
    const bar = await find();
    replayFrom('2026-11-05');
    await settled(bar, '1 so far');
    act(() => {
      useReplayStore.getState().setPlaying(true);
      const { data, setData } = useChartDataStore.getState();
      if (data !== null) setData({ ...data, series: null });
    });
    expect(status(bar)).toHaveTextContent('Looking…');
    await act(() => new Promise((resolve) => setTimeout(resolve, 350)));
    expect(cursor()).toBe('2026-11-05');
    expect(useReplayStore.getState().playing).toBe(true);
  });

  it('runs straight to the next one, unticked it plays on, and a practice has no jump', async () => {
    stub();
    useFindStore.setState({ text: 'close > 1', pauses: false });
    useReplayStore.setState({ speed: 10 });
    const user = userEvent.setup();
    const bar = await find();
    replayFrom('2026-11-02');
    await settled(bar, 'None so far');
    const run = within(bar).getByRole('button', { name: 'Run to the next one' });
    await user.click(run);
    expect(cursor()).toBe('2026-11-04');
    expect(useReplayStore.getState().forecastFrom).toBe('2026-11-02'); // not a new start
    expect(status(bar)).toHaveTextContent('1 of 1 so far');
    act(() => {
      useReplayStore.getState().setPlaying(true);
    });
    await waitFor(() => {
      expect(cursor()).toBe('2026-11-09');
    });
    expect(useReplayStore.getState().playing).toBe(true);
    act(() => {
      useReplayStore.getState().setPlaying(false);
      useReplayStore.getState().setCursor('2026-11-12');
    });
    await user.click(run);
    expect(cursor()).toBe('2026-11-12');
    expect(useUiStore.getState().toast?.message).toBe(
      'It does not become true again before the latest bar',
    );
    act(() => {
      usePracticeStore.getState().begin({ symbol: 'AAPL', interval: '1D', start: '2026-11-12' });
    });
    expect(run).not.toBeInTheDocument();
    expect(within(bar).getByRole('checkbox', { name: 'Pause Play there' })).toBeInTheDocument();
  });

  it('shows the same whatever comes after the replay’s bar', async () => {
    const shown: string[] = [];
    for (const times of [TIMES, TIMES.slice(0, 2)]) {
      stub(() => times);
      useFindStore.setState({ text: 'close > 1', open: false });
      const bar = await find();
      replayFrom('2026-11-09');
      await settled(bar, '2 so far');
      shown.push(bar.innerHTML, JSON.stringify(liveEngine().found));
      document.body.replaceChildren();
      act(() => {
        useReplayStore.getState().exit();
      });
      engines.length = 0;
    }
    expect(shown.slice(2)).toEqual(shown.slice(0, 2));
  });
});
