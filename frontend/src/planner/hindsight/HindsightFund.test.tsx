import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { HindsightFund as Fund } from '../../api/hindsight.ts';
import {
  DEFAULT_HINDSIGHT,
  fromMarket,
  readHindsight,
  toHindsight,
  useHindsightStore,
} from '../../store/hindsightStore.ts';
import { DEFAULT_FORM } from '../../store/plannerStore.ts';
import { HINDSIGHT } from '../../test/hindsightBody.ts';
import { jobRoutes, renderWithQuery, stubApi } from '../../test/render.tsx';
import { HindsightFund } from './HindsightFund.tsx';
import { HindsightMore } from './HindsightMore.tsx';
import type { HindsightRun } from './hindsightRun.ts';

const RUN: HindsightRun = {
  request: { assets: [{ symbol: 'AAPL', weight: 1 }], end: null } as HindsightRun['request'],
  form: DEFAULT_HINDSIGHT,
  result: HINDSIGHT,
};
const side = (deposited: number, final: number, taxes: number) => ({
  ...HINDSIGHT.route,
  deposited,
  final,
  profit: final - deposited,
  taxes,
});
const FUND: Fund = {
  account: side(50_000, 100_000, 12_000),
  both: side(50_000, 108_000, 7_000),
  fund: side(18_000, 45_000, 0),
  rest: side(32_000, 63_000, 7_000),
  exempt_from: '2027-03-01',
  locked: true,
  line: {
    dates: ['2021-03-01', '2023-01-02', '2026-11-20'],
    account: [50_000, 70_000, 100_000],
    both: [50_000, 72_000, 108_000],
  },
  actions: HINDSIGHT.actions,
};
const press = (name: string) => screen.getByRole('button', { name });

beforeEach(() => {
  useHindsightStore.setState({ form: DEFAULT_HINDSIGHT, colours: {} });
});

describe('HindsightFund (MX9)', () => {
  const show = (answer: Fund = FUND) => {
    const sent: unknown[] = [];
    stubApi(
      jobRoutes(
        '/api/planner/hindsight/fund/job',
        '/api/planner/hindsight/fund/jobs',
        answer,
        (init) => sent.push(JSON.parse(init?.body as string)),
      ),
    );
    renderWithQuery(<HindsightFund run={RUN} />);
    return sent;
  };
  const rows = () =>
    within(screen.getByRole('table', { name: 'With a study fund' }))
      .getAllByRole('row')
      .slice(1)
      .map((row) =>
        within(row)
          .getAllByRole('cell')
          .map((c) => c.textContent),
      );

  it('sets the fund first beside the account alone, and says what it does not count', async () => {
    const sent = show();
    const user = userEvent.setup();
    await user.click(press('Compare with a study fund'));
    expect(await screen.findByText(/₪8,000\.00 more than the account alone/)).toBeVisible();
    expect(sent[0]).toMatchObject({
      end: HINDSIGHT.end,
      fund: { ceiling: 18_854, management_pct: 0.55, deposit_pct: 0 },
    });
    expect(rows().map((r) => r[0])).toEqual([
      'All of it in the account',
      'With the fund first',
      'Of it, in the fund',
      'Of it, in the account',
    ]);
    expect(rows()[2]).toEqual(expect.arrayContaining(['₪18,000.00', '₪45,000.00', '₪0.00']));
    expect(screen.getByText(/ends before 01\/03\/2027.* is not exempt/)).toBeVisible();
    expect(screen.getByText('not counted here')).toBeVisible();
    expect(
      screen.getByRole('table', { name: 'What was bought and sold in the fund' }),
    ).toBeVisible();
    // Another fee is another question.
    await user.clear(screen.getByLabelText('The fund’s management fee % a year'));
    await user.type(screen.getByLabelText('The fund’s management fee % a year'), '0.3');
    await user.tab();
    expect(screen.queryByRole('table', { name: 'With a study fund' })).toBeNull();
    await user.click(press('Compare with a study fund'));
    await waitFor(() => {
      expect(sent[1]).toMatchObject({ fund: { ceiling: 18_854, management_pct: 0.3 } });
    });
  });

  it('has no second account when all of it fits, and a dear fund leaves less', async () => {
    show({
      ...FUND,
      both: side(50_000, 99_000, 0),
      rest: null,
      locked: false,
      exempt_from: '2020-01-01',
    });
    await userEvent.click(press('Compare with a study fund'));
    expect(await screen.findByText(/₪1,000\.00 less than the account alone/)).toBeVisible();
    expect(rows()).toHaveLength(2);
    expect(screen.getByText(/is exempt from 01\/01\/2020/)).toBeVisible();
  });
});

describe('the surtax (MX9)', () => {
  it('is off, asks for the other income once it is on, and is sent only then', async () => {
    renderWithQuery(<HindsightMore />);
    const user = userEvent.setup();
    const sent = () => toHindsight(useHindsightStore.getState().form).taxes;
    await user.click(screen.getByText('Tax, dollar and CPI'));
    const box = screen.getByRole('checkbox', { name: /^Count the surtax/ });
    expect(box).not.toBeChecked();
    expect(screen.queryByLabelText(/^Other income/)).toBeNull();
    await user.click(box);
    const income = screen.getByLabelText('Other income a year ₪ (2026)');
    await user.clear(income);
    await user.type(income, '300000');
    await user.tab();
    expect(sent()).toMatchObject({ surtax: true, other_income: 300_000 });
    expect(screen.getByText(/on gains and the surtax, with the dollar/)).toBeVisible();
    await user.click(box);
    expect(sent()).toMatchObject({ surtax: false, other_income: 0 });
    // What was typed is kept for the next time.
    expect(useHindsightStore.getState().form.taxes.income).toBe(300_000);
  });

  it('stays as it was when the Market plan is copied, and in a form stored before it', () => {
    const taxes = { ...DEFAULT_HINDSIGHT.taxes, surtax: true, income: 5 };
    const form = { ...DEFAULT_HINDSIGHT, taxes };
    expect(fromMarket(DEFAULT_FORM, form).taxes).toMatchObject({ surtax: true, income: 5 });
    const read = readHindsight({
      ...DEFAULT_HINDSIGHT,
      fund: undefined,
      taxes: { gains: 20, dividend: null, base: 'law' },
    });
    expect(read.taxes).toEqual({
      gains: 20,
      dividend: null,
      base: 'law',
      surtax: false,
      income: 0,
    });
    expect(read.fund).toEqual({ ceiling: null, management: null });
  });
});
