import { useState } from 'react';

import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { HindsightCell, HindsightPeriod, HindsightRow } from '../../api/hindsight.ts';
import {
  DEFAULT_HINDSIGHT,
  monthsLater,
  NEW_EVERY,
  useHindsightStore,
} from '../../store/hindsightStore.ts';
import { useUiStore } from '../../store/uiStore.ts';
import { HINDSIGHT, SIDE } from '../../test/hindsightBody.ts';
import { jobRoutes, jsonResponse, renderWithQuery, stubApi } from '../../test/render.tsx';
import { Timing } from './HindsightCompare.tsx';
import { HindsightPeriods } from './HindsightPeriods.tsx';
import { mapRows, spread, strength } from './hindsightPeriod.ts';
import type { HindsightRun } from './hindsightRun.ts';

const FORM = {
  ...DEFAULT_HINDSIGHT,
  deposits: [{ date: '2021-01-31', amount: 50_000 }],
  every: [{ ...NEW_EVERY, start: '2021-06-01' }],
};
const RUN: HindsightRun = {
  request: { assets: [{ symbol: 'AAPL', weight: 1 }], end: null } as HindsightRun['request'],
  form: FORM,
  result: HINDSIGHT,
};
const period = (
  shift: number,
  years: number | null,
  final: number,
  even: number,
  real: number | null = 0.2,
  more: Partial<HindsightPeriod> = {},
): HindsightPeriod => ({
  shift,
  years,
  start: `${String(2021 + shift / 12)}-01-31`,
  end: `${String(2021 + shift / 12 + (years ?? 3))}-01-31`,
  trading: 2,
  route: { final, yearly: 0.25, yearly_real: real },
  even: { final: even, yearly: 0.1, yearly_real: 0.08 },
  ...more,
});
const timing = (key: string, final: number, days: string[]): HindsightRow => ({
  key,
  month: null,
  switches: true,
  changed: false,
  days,
  side: { ...SIDE, final },
});
const CELL: HindsightCell = {
  start: '2022-01-31',
  end: '2024-01-31',
  route: { ...SIDE, final: 77_000 },
  even: SIDE,
  index: null,
  timing: [
    timing('yours', 77_000, ['2022-01-31', '2022-06-01']),
    timing('one_best', 99_000, ['2022-03-08']),
  ],
  actions: HINDSIGHT.actions,
};
/** The periods of a run, and a button that puts another one on screen. */
function Host() {
  const [run, setRun] = useState(RUN);
  return (
    <>
      <HindsightPeriods run={run} />
      <button
        type="button"
        onClick={() => {
          setRun({ ...RUN });
        }}
      >
        Another run
      </button>
    </>
  );
}
const press = (name: string | RegExp) => screen.getByRole('button', { name });
const cells = (table: string, name: string) =>
  within(
    within(screen.getByRole('table', { name: table }))
      .getByText(name)
      .closest('tr') as HTMLElement,
  )
    .getAllByRole('cell')
    .map((c) => c.textContent);

beforeEach(() => {
  useHindsightStore.setState({ form: FORM, colours: {} });
});

describe('HindsightPeriods (MX6)', () => {
  it('draws a map whose cell opens its period, and moves the form to its dates', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    const note = (init: RequestInit | undefined) => sent.push(JSON.parse(init?.body as string));
    const periods = [
      period(-12, 1, 90_000, 100_000, -0.05, { trading: 1 }),
      period(0, 1, 150_000, 100_000),
      period(0, 2, 420_000, 100_000, 0.6),
      period(12, 1, 100_000, 100_000, null),
    ];
    const left_out = [{ shift: 12, years: 2, why: 'At most 2,000 deposits' }];
    const body = { of: 'map', stocks: 2, periods, left_out, step: 12, separate: null };
    stubApi({
      ...jobRoutes(
        '/api/planner/hindsight/periods/job',
        '/api/planner/hindsight/periods/jobs',
        body,
        note,
      ),
      ...jobRoutes(
        '/api/planner/hindsight/period/job',
        '/api/planner/hindsight/period/jobs',
        CELL,
        note,
      ),
    });
    renderWithQuery(<HindsightPeriods run={RUN} />);
    await user.click(press('Draw the map'));
    const map = await screen.findByRole('table', { name: 'Other periods: a map' });
    expect(sent).toEqual([{ ...RUN.request, end: HINDSIGHT.end, of: 'map' }]);
    expect(within(map).getByText('31/01/2021 (yours)')).toBeVisible();
    const cell = press('From 31/01/2020, 1 year');
    // Fewer stocks to choose from: marked, and said under the map.
    expect(cell).toHaveTextContent('0.90×*−5.00%');
    expect(screen.getByText(/Not all of the 2 stocks traded/)).toBeVisible();
    // A hole says why.
    expect(within(map).getByTitle('At most 2,000 deposits')).toHaveTextContent('—');
    expect(within(map).getByTitle('No prices for it')).toBeVisible();
    // By the gap: under an equal split; by the return: a loss.
    const painted = (name: string) => press(name).closest('td')?.className;
    const [gap, even] = [painted('From 31/01/2021, 2 years'), painted('From 31/01/2022, 1 year')];
    expect(even).toBe('');
    await user.selectOptions(screen.getByLabelText('Paint by'), 'Yearly return, real');
    expect(painted('From 31/01/2021, 2 years')).toBe(gap);
    expect(painted('From 31/01/2021, 1 year')).not.toBe(gap);

    await user.click(press('From 31/01/2021, 2 years'));
    await waitFor(() => {
      expect(cells('The numbers of this period', 'Final sum, net')[1]).toBe('₪77,000.00');
    });
    expect(sent[1]).toEqual({ ...RUN.request, end: HINDSIGHT.end, shift: 0, until: '2023-01-31' });
    expect(cells('When to deposit', 'All of it on the one best day').slice(1, 4)).toEqual([
      '08/03/2022', '₪99,000.00', '+₪22,000.00',
    ]); // prettier-ignore
    const done = screen.getByRole('table', { name: 'What was bought and sold in this period' });
    expect(within(done).queryByText('Deposit')).toBeNull();

    await user.click(press('From 31/01/2020, 1 year'));
    await user.click(press('Use these dates'));
    const { form } = useHindsightStore.getState();
    expect(form.deposits).toEqual([{ date: '2020-01-31', amount: 50_000 }]);
    expect([form.every[0]?.start, form.end]).toEqual(['2020-06-01', '2021-01-31']);
    useUiStore.getState().toast?.action?.run();
    expect(useHindsightStore.getState().form).toEqual(FORM);
  });

  it('goes on with the last cell asked when another was on its way', async () => {
    const user = userEvent.setup();
    let asked = 0;
    stubApi({
      ...jobRoutes('/api/planner/hindsight/periods/job', '/api/planner/hindsight/periods/jobs', {
        of: 'map', stocks: 2, step: 12, separate: null, left_out: [],
        periods: [period(0, 1, 2, 1), period(0, 2, 2, 1)],
      }), // prettier-ignore
      '/api/planner/hindsight/period/job': () => {
        asked += 1;
        const state = asked === 1 ? 'running' : 'done';
        return jsonResponse({ id: `p${String(asked)}`, state, done_pct: 5, left_seconds: null });
      },
      '/api/planner/jobs/p1': () =>
        jsonResponse({ id: 'p1', state: 'running', done_pct: 5, left_seconds: null }),
      '/api/planner/hindsight/period/jobs/p2': { body: CELL },
    });
    renderWithQuery(<HindsightPeriods run={RUN} />);
    await user.click(press('Draw the map'));
    await screen.findByRole('table', { name: 'Other periods: a map' });
    await user.click(press('From 31/01/2021, 1 year'));
    expect(await screen.findByRole('button', { name: 'Cancel' })).toBeVisible();
    await user.click(press('From 31/01/2021, 2 years'));
    expect(await screen.findByRole('table', { name: 'The numbers of this period' })).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Cancel' })).toBeNull();
  });

  it('stops a period on its way when another run takes the map away', async () => {
    const user = userEvent.setup();
    const stopped: string[] = [];
    const running = { id: 'p1', state: 'running', done_pct: 5, left_seconds: null };
    stubApi({
      ...jobRoutes('/api/planner/hindsight/periods/job', '/api/planner/hindsight/periods/jobs', {
        of: 'map', stocks: 2, step: 12, separate: null, left_out: [], periods: [period(0, 1, 2, 1)],
      }), // prettier-ignore
      '/api/planner/hindsight/period/job': () => jsonResponse(running),
      '/api/planner/jobs/p1': (_url, init) => {
        if (init?.method === 'DELETE') stopped.push('p1');
        return jsonResponse(running);
      },
    });
    renderWithQuery(<Host />);
    await user.click(press('Draw the map'));
    await user.click(await screen.findByRole('button', { name: 'From 31/01/2021, 1 year' }));
    expect(await screen.findByRole('button', { name: 'Cancel' })).toBeVisible();
    await user.click(press('Another run'));
    expect(press('Draw the map')).toBeVisible();
    await waitFor(() => {
      expect(stopped).toEqual(['p1']);
    });
  });

  it('spreads every start, and says how few of them are separate', async () => {
    const periods = [
      period(-12, null, 100, 100, 0.1),
      period(0, null, 300, 100, 0.3),
      period(12, null, 200, 100, 0.2),
    ];
    stubApi(
      jobRoutes('/api/planner/hindsight/periods/job', '/api/planner/hindsight/periods/jobs', {
        of: 'starts', stocks: 2, periods, step: 1, separate: 1.67,
        left_out: [{ shift: 24, years: null, why: 'No rate on 2023-01-31' }],
      }), // prettier-ignore
    );
    renderWithQuery(<HindsightPeriods run={RUN} />);
    await userEvent.click(press('Run every start'));
    await screen.findByRole('table', { name: 'Every start in history' });
    expect(cells('Every start in history', 'Times an equal split').slice(1)).toEqual([
      '1.00× (31/01/2020)', '2.00×', '3.00× (31/01/2021)', '3.00×', '100.00%',
    ]); // prettier-ignore
    expect(screen.getByText('1.67 separate periods')).toBeVisible();
    expect(screen.getByText(/1 more could not run: No rate on 31\/01\/2023/)).toBeVisible();
    expect(screen.getByRole('img', { name: /Best route and Equal split/ })).toBeVisible();
  });
});

describe('other periods, in words and rows (MX6)', () => {
  it('paints twice as strongly as a half is weak, and nothing that shows as even', () => {
    expect(strength(period(0, 1, 2, 1), 'gap')).toEqual({ up: true, step: 2 });
    expect(strength(period(0, 1, 1, 2), 'gap')).toEqual({ up: false, step: 2 });
    expect(strength(period(0, 1, 1.001, 1), 'gap')).toBeNull();
    expect(strength(period(0, 1, 1, 1, -0.3), 'real')).toEqual({ up: false, step: 2 });
    expect(strength(period(0, 1, 1, 1, null), 'real')).toBeNull();
  });

  it('leaves a hole where a period has no prices, and no spread of nothing', () => {
    const { years, rows } = mapRows([period(0, 1, 1, 1), period(-12, 3, 1, 1)]);
    expect(years).toEqual([1, 3]);
    expect(rows.map((r) => r.cells.map((c) => c?.years))).toEqual([
      [undefined, 3],
      [1, undefined],
    ]);
    expect(spread([])).toEqual([]);
    expect(spread([period(12, null, 2, 1)])[0]).toMatchObject({ own: '—', below: null });
  });

  it('moves a day by months as the backend does', () => {
    expect(monthsLater('2021-01-31', 1)).toBe('2021-02-28');
    expect(monthsLater('2020-02-29', -12)).toBe('2019-02-28');
    expect(monthsLater('2021-06-15', -7)).toBe('2020-11-15');
    expect(monthsLater('', 5)).toBe('');
  });

  it('says why a plan of the best days has no better deposits', () => {
    renderWithQuery(<Timing rows={[timing('yours', 1, ['2021-01-01'])]} />);
    expect(screen.getByText(/trades on the best days/)).toBeVisible();
  });
});
