import { useState } from 'react';

import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { HindsightRow } from '../../api/hindsight.ts';
import { DEFAULT_HINDSIGHT, NEW_EVERY, useHindsightStore } from '../../store/hindsightStore.ts';
import { HINDSIGHT, SIDE } from '../../test/hindsightBody.ts';
import { jobRoutes, jsonResponse, renderWithQuery, stubApi } from '../../test/render.tsx';
import { HindsightCompare } from './HindsightCompare.tsx';
import type { HindsightRun } from './hindsightRun.ts';
import { costs, ladderRows, often, rungs } from './hindsightCompared.ts';
import { HindsightDeposits } from './HindsightDeposits.tsx';

const START = '/api/planner/hindsight/compare/job';
const RESULTS = '/api/planner/hindsight/compare/jobs';
const RUN: HindsightRun = {
  request: { assets: [{ symbol: 'AAPL', weight: 1 }], end: null } as HindsightRun['request'],
  form: DEFAULT_HINDSIGHT,
  result: HINDSIGHT,
};
const row = (key: string, final: number, more: Partial<HindsightRow> = {}): HindsightRow => ({
  key,
  month: null,
  switches: true,
  changed: false,
  side: { ...SIDE, final, profit: final - 60_000 },
  ...more,
});
/** The comparisons of a run, and a button that puts another one on screen. */
function Host() {
  const [run, setRun] = useState(RUN);
  return (
    <>
      <HindsightCompare run={run} />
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
const press = (name: string) => screen.getByRole('button', { name });
const cells = (table: string, name: string) =>
  within(
    within(screen.getByRole('table', { name: table }))
      .getByText(name)
      .closest('tr') as HTMLElement,
  )
    .getAllByRole('cell')
    .map((c) => c.textContent);

describe('HindsightCompare (MX5)', () => {
  const show = (of: string, rows: HindsightRow[], sent?: (body: unknown) => void) => {
    stubApi(
      jobRoutes(START, RESULTS, { of, rows }, (init) => sent?.(JSON.parse(init?.body as string))),
    );
    renderWithQuery(<Host />);
  };

  it('asks one comparison of the run, until the run’s own last day, and only on a click', async () => {
    const sent: unknown[] = [];
    const rows = [row('equal', 80_000), row('one_stock', 75_000), row('each_deposit', 98_000)];
    show('ladder', rows, (body) => sent.push(body));
    expect(sent).toEqual([]);
    await userEvent.click(press('Show the ladder'));
    const table = 'What knowing the future was worth';
    await waitFor(() => {
      expect(cells(table, 'The one best stock').slice(1, 3)).toEqual(['₪75,000.00', '−₪5,000.00']);
    });
    expect(sent).toEqual([{ ...RUN.request, end: HINDSIGHT.end, of: 'ladder' }]);
    expect(cells(table, 'The best stock for each deposit')[2]).toBe('+₪23,000.00');
    // Beside the ladder, not rungs of it.
    expect(cells(table, 'Your plan: best route').slice(1, 3)).toEqual(['₪100,000.00', '']);
    expect(cells(table, 'S&P 500')[2]).toBe('');
    expect(screen.getByText(/Here no one stock beat the equal split/)).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Show the ladder' })).toBeNull();
    // Another run: its own comparisons are not asked yet.
    await userEvent.click(press('Another run'));
    expect(press('Show the ladder')).toBeVisible();
    expect(screen.queryByRole('table', { name: table })).toBeNull();
  });

  it('says how far the best month is from the worst, and shows a rhythm’s months', async () => {
    show('often', [
      row('24', 90_000, { month: 3 }),
      row('24', 80_000, { month: 4 }),
      row('12', 70_000, { month: 1 }),
      row('12', 100_000, { month: 2 }),
      row('12', 90_000, { month: 5 }),
      row('1', 110_000, { month: 1 }),
      row('24', 60_000, { month: 3, switches: false }),
    ]);
    await userEvent.click(press('Compare the rhythms'));
    await screen.findByRole('table', { name: 'How often to decide' });
    const table = 'How often to decide';
    expect(cells(table, 'Every year').slice(1, 6)).toEqual([
      'Feb', '₪100,000.00', '₪90,000.00', 'Jan', '₪70,000.00',
    ]); // prettier-ignore
    expect(cells(table, 'Every 2 years')[3]).toBe('₪85,000.00');
    expect(cells(table, 'Every 2 years').at(-1)).toBe('₪60,000.00');
    expect(cells(table, 'Every month')[1]).toBe('All');
    const months = screen.getByLabelText('The months of');
    expect(months).toHaveDisplayValue('Every year');
    expect(within(months).queryByText('Every month')).toBeNull();
    await userEvent.selectOptions(months, 'Every 2 years');
    expect(screen.getByRole('img', { name: /every 2 years/ })).toBeVisible();
  });

  it('puts what each input takes in order, and says when the route is another one', async () => {
    show('costs', [
      row('plan', 100_000),
      row('commissions', 100_500),
      row('taxes', 112_000, { changed: true }),
      row('dollar', 95_000, { changed: true }),
    ]);
    await userEvent.click(press('Show what each input costs'));
    const table = await screen.findByRole('table', { name: 'What each input costs' });
    const names = within(table).getAllByRole('row').slice(1);
    expect(names.map((r) => r.firstChild?.textContent)).toEqual([
      'Tax', 'Commissions', 'The dollar’s moves',
    ]); // prettier-ignore
    expect(cells('What each input costs', 'Tax').slice(2)).toEqual([
      '+₪12,000.00', '20.00%', 'Another one',
    ]); // prettier-ignore
    expect(cells('What each input costs', 'Commissions').at(-1)).toBe('The same');
    expect(screen.getByText(/The differences do not add up/)).toBeVisible();
  });

  it('sets the plan’s own deposits beside the other ways, and says why one failed', async () => {
    show('schedules', [row('0', 130_000), row('6', 105_000)]);
    await userEvent.click(press('Compare the ways to deposit'));
    const table = 'The same sum, put in another way';
    await screen.findByRole('table', { name: table });
    expect(cells(table, 'As your plan does')[1]).toBe('₪100,000.00');
    expect(cells(table, 'Once, on the first day')[1]).toBe('₪130,000.00');
    expect(cells(table, 'Every half year')[1]).toBe('₪105,000.00');
    stubApi({
      [START]: () =>
        jsonResponse({ status: 503, title: 'x', detail: 'No prices now', code: 'x' }, 503),
    });
    await userEvent.click(press('Show the ladder'));
    expect(await screen.findByText('No prices now')).toBeVisible();
    expect(press('Show the ladder')).toBeEnabled();
  });

  it('stops a comparison of a run that is no longer on screen', async () => {
    const calls: string[] = [];
    stubApi({
      [START]: () =>
        jsonResponse({ id: 'job', state: 'running', done_pct: 10, left_seconds: null }),
      '/api/planner/jobs/job': (_url, init) => {
        calls.push(init?.method ?? 'GET');
        return jsonResponse({ id: 'job', state: 'running', done_pct: 10, left_seconds: null });
      },
    });
    renderWithQuery(<Host />);
    await userEvent.click(press('Show the ladder'));
    expect(await screen.findByRole('button', { name: 'Cancel' })).toBeVisible();
    await userEvent.click(press('Another run'));
    await waitFor(() => {
      expect(press('Show the ladder')).toBeVisible();
    });
    expect(calls).toContain('DELETE');
  });
});

describe('the comparisons’ rows (MX5)', () => {
  it('has no steps for a ladder of one rung, and no rhythm with nothing found', () => {
    const none = { ...HINDSIGHT, index: null };
    expect(ladderRows(rungs([row('equal', 1)], none))).toEqual([]);
    expect(rungs([row('equal', 1)], none)).toHaveLength(2);
    expect(often([row('12', 5, { switches: false })])).toEqual([]);
    expect(costs([row('plan', 5)])).toEqual([]);
  });
});

describe('HindsightDeposits (MX5)', () => {
  it('draws the deposits of a repeated one before a run, and nothing for a single one', async () => {
    const sent: unknown[] = [];
    stubApi({
      '/api/planner/hindsight/deposits': (_url, init) => {
        sent.push(JSON.parse(init?.body as string));
        return jsonResponse({
          dates: ['2020-01-01', '2020-02-01', '2020-03-01'],
          amounts: [10_000, 500, 600],
          total: 11_100,
          end: '2021-01-01',
        });
      },
    });
    useHindsightStore.setState({ form: DEFAULT_HINDSIGHT });
    renderWithQuery(<HindsightDeposits />);
    expect(screen.queryByText('All the deposits')).toBeNull();
    expect(sent).toEqual([]);
    useHindsightStore
      .getState()
      .update({ every: [{ ...NEW_EVERY, start: '2020-02-01' }], currency: 'USD' });
    expect(await screen.findByText('3 deposits, $11,100.00 in all')).toBeVisible();
    expect(screen.getByRole('img', { name: /^3 deposits until 01\/01\/2021/ })).toBeVisible();
    expect(Object.keys(sent[0] as object).sort()).toEqual([
      'deposits', 'end', 'inflation', 'recurring',
    ]); // prettier-ignore
  });
});
