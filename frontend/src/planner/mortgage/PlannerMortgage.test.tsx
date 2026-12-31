import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type {
  HoldingMortgageRequest,
  MortgageMix,
  MortgageRequest,
  MortgageSweepRequest,
  RefinanceRequest,
} from '../../api/mortgage.ts';
import { exampleMortgage, useMortgageStore } from '../../store/mortgageStore.ts';
import { sanitizePersisted, usePlannerStore } from '../../store/plannerStore.ts';
import { HISTORY, MORTGAGE, REFINANCED, REFINANCE_HISTORY } from '../../test/mortgageBody.ts';
import { jobRoutes, jsonResponse, renderWithQuery, stubApi } from '../../test/render.tsx';
import { PlannerMortgage } from './PlannerMortgage.tsx';
import { mortgageStory } from './mortgageWords.ts';

const PATH = '/api/planner/mortgage';
const HOLDING = {
  account_id: 7,
  symbol: 'AAPL',
  chart_symbol: 'AAPL',
  model: false,
  currency: 'USD',
  units: 1000,
};
const LEDGER = {
  '/api/ledger/accounts': { body: [{ id: 7, name: 'Brokerage' }] },
  '/api/ledger/holdings': { body: { holdings: [HOLDING] } },
};

beforeEach(() => {
  useMortgageStore.setState({ form: exampleMortgage(), mode: 'repay' });
  usePlannerStore.setState({ ...sanitizePersisted(null) });
});

const press = (name: string) => screen.getByRole('button', { name });
const cells = (table: string, row: RegExp) =>
  within(within(screen.getByRole('table', { name: table })).getByRole('row', { name: row }))
    .getAllByRole('cell')
    .map((c) => c.textContent);

describe('PlannerMortgage', () => {
  it('runs the example, marks it once an input changes, and draws worlds of the same run', async () => {
    const user = userEvent.setup();
    const sent: MortgageRequest[] = [];
    stubApi({
      ...LEDGER,
      [PATH]: (_url, init) => {
        const request = JSON.parse(init?.body as string) as MortgageRequest;
        sent.push(request);
        const drawn = [4.5, 8.3, 13];
        return jsonResponse(
          request.draw
            ? { ...MORTGAGE, worlds: 1000, options: MORTGAGE.options.map((o) => ({ ...o, drawn })) }
            : MORTGAGE,
        );
      },
    });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    await user.click(press('Run'));
    expect(await screen.findByText(/^After the account’s fees, above 5\.57%/)).toBeVisible();
    expect(cells('The three ways', /^The bank’s fee/)).toEqual([
      'The bank’s fee',
      '₪0.00',
      '₪60.00',
      '₪60.00',
    ]);
    expect(cells('The three ways', /^What investing leaves/).slice(2)).toEqual([
      '+₪15,314.00',
      '−₪9,251.00',
    ]);
    expect(screen.queryByRole('table', { name: 'What is sold' })).toBeNull();

    await user.selectOptions(screen.getByLabelText('Investing against'), 'Repay and lower');
    expect(screen.getByText('Repay and lower ahead')).toBeVisible();

    // The worlds are of the run on screen, also after an input changed.
    await user.click(screen.getByLabelText('All of the track'));
    expect(screen.getByText('The inputs changed since this run.')).toBeVisible();
    await user.click(press('Draw worlds of the rate and the CPI'));
    expect(await screen.findByText(/^Drawn worlds: half/)).toBeVisible();
    expect(cells('The return that decides', /half are below/).slice(1)).toEqual(['8.30%', '8.30%']);
    expect(sent.map((r) => [r.draw, r.amount])).toEqual([
      [false, 100_000],
      [true, 100_000],
    ]);
    expect(screen.getByText('The inputs changed since this run.')).toBeVisible();
  });

  it('asks the ledger when the money is a holding’s, and shows what is sold', async () => {
    const user = userEvent.setup();
    let sent: HoldingMortgageRequest | null = null;
    stubApi({
      ...LEDGER,
      '/api/ledger/repay-mortgage': (_url, init) => {
        sent = JSON.parse(init?.body as string) as HoldingMortgageRequest;
        const sale = { units: 300, gross: 110_000, fee: 10, tax: 5000, net: 104_990 };
        return jsonResponse({
          ...MORTGAGE,
          symbol: 'AAPL',
          currency: 'USD',
          held: 1000,
          price: 150,
          exempt: false,
          sales: [
            { ...sale, after: 'shorter' },
            { ...sale, after: 'lower', units: 290 },
          ],
        });
      },
    });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    await user.selectOptions(
      screen.getByLabelText('It comes from'),
      'A sale of one of my holdings',
    );
    expect(press('Run')).toBeDisabled();
    await screen.findByLabelText('Holding');
    await user.selectOptions(
      screen.getByLabelText('Holding'),
      await screen.findByRole('option', { name: 'AAPL, Brokerage' }),
    );
    await user.click(press('Run'));
    expect(await screen.findByRole('table', { name: 'What is sold' })).toBeVisible();
    expect(cells('What is sold', /^Units/)).toEqual(['Units', '300', '290']);
    expect(sent).toMatchObject({ account_id: 7, symbol: 'AAPL', price: null, amount: 100_000 });
  });

  it('puts a refusal under its field, and an edit clears it', async () => {
    const user = userEvent.setup();
    const problem = {
      status: 422,
      title: 'x',
      detail: 'Repay up to it',
      code: 'invalid_plan',
      field: 'mortgage_amount',
    };
    stubApi({ ...LEDGER, [PATH]: () => jsonResponse(problem, 422) });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    await user.click(press('Run'));
    expect(await screen.findByText('Repay up to it')).toBeVisible();
    expect(screen.getByLabelText('Amount repaid ₪')).toBeInvalid();
    await user.click(screen.getByLabelText('All of the track'));
    expect(screen.queryByText('Repay up to it')).toBeNull();
  });

  it('keeps the run on screen when its draw fails, and says so after an edit too', async () => {
    const user = userEvent.setup();
    let refuse = (): void => undefined;
    const problem = {
      status: 422,
      title: 'x',
      detail: 'The day has passed',
      code: 'invalid_plan',
      field: 'mortgage_day',
    };
    stubApi({
      ...LEDGER,
      [PATH]: (_url, init) =>
        (JSON.parse(init?.body as string) as MortgageRequest).draw
          ? new Promise((resolve) => {
              refuse = () => {
                resolve(jsonResponse(problem, 422));
              };
            })
          : jsonResponse(MORTGAGE),
    });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    await user.click(press('Run'));
    await user.click(await screen.findByRole('button', { name: /^Draw worlds/ }));
    refuse();
    expect(await screen.findByText('Worlds not drawn: The day has passed')).toBeVisible();
    expect(screen.getByLabelText('Repaid on')).toBeInvalid();
    // After an edit it is of the earlier run alone.
    await user.click(screen.getByLabelText('All of the track'));
    expect(screen.getByText('Worlds not drawn: The day has passed')).toBeVisible();
    expect(screen.getByLabelText('Repaid on')).toBeValid();
    expect(screen.getByRole('table', { name: 'The three ways' })).toBeVisible();
  });

  it('draws no worlds of the last run while another runs', async () => {
    const user = userEvent.setup();
    let answer = (): void => undefined;
    let runs = 0;
    stubApi({
      ...LEDGER,
      [PATH]: () => {
        runs += 1;
        return runs === 1
          ? jsonResponse(MORTGAGE)
          : new Promise((resolve) => {
              answer = () => {
                resolve(jsonResponse(MORTGAGE));
              };
            });
      },
    });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    await user.click(press('Run'));
    const draw = await screen.findByRole('button', { name: /^Draw worlds/ });
    await user.click(press('Run'));
    // Its answer would land over the new run's.
    expect(draw).toBeDisabled();
    answer();
    await waitFor(() => {
      expect(draw).toBeEnabled();
    });
  });

  it('drops the average rates typed when another track is repaid', async () => {
    const user = userEvent.setup();
    stubApi(LEDGER);
    renderWithQuery(<PlannerMortgage hidden={false} />);
    const typeIt = async () => {
      await user.selectOptions(
        screen.getByLabelText('Average rate of new mortgages on the day'),
        'Typed',
      );
      await user.selectOptions(
        screen.getByLabelText('Average rate of new mortgages at the grant'),
        'Typed',
      );
    };
    const sent = () => useMortgageStore.getState().form;
    await typeIt();
    await user.selectOptions(screen.getByLabelText('Repaid from'), '2');
    expect(sent()).toMatchObject({ track: 2, ownAverage: false, ownGranted: false });
    // Another track removed leaves them, the repaid one takes them with it.
    await typeIt();
    await user.click(press('Remove track 1'));
    expect(sent()).toMatchObject({ track: 1, ownAverage: true, ownGranted: true });
    await user.click(press('Remove track 2'));
    expect(sent()).toMatchObject({ track: 0, ownAverage: false, ownGranted: false });
  });

  it('runs again once a refused rate is not the one used', async () => {
    const user = userEvent.setup();
    stubApi({ ...LEDGER, [PATH]: () => jsonResponse(MORTGAGE) });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    const from = screen.getByLabelText('Average rate of new mortgages on the day');
    await user.selectOptions(from, 'Typed');
    const rate = screen.getByLabelText('Average rate on the day % a year');
    await user.clear(rate);
    await user.type(rate, '60');
    await user.tab();
    await user.selectOptions(from, 'published');
    await user.click(press('Run'));
    expect(await screen.findByText(/^After the account’s fees/)).toBeVisible();
  });

  it('keeps the repaid track when another is removed', async () => {
    const user = userEvent.setup();
    stubApi(LEDGER);
    renderWithQuery(<PlannerMortgage hidden={false} />);
    await user.selectOptions(screen.getByLabelText('Repaid from'), '2');
    await user.click(press('Remove track 1'));
    expect(screen.getByLabelText('Repaid from')).toHaveDisplayValue(
      'Track 2: variable rate, CPI-linked',
    );
    await user.click(press('Remove track 2'));
    expect(screen.getByLabelText('Repaid from')).toHaveDisplayValue('Track 1: prime');
  });

  it('says when no return makes the two equal', () => {
    const [shorter, lower] = MORTGAGE.options;
    if (shorter === undefined || lower === undefined) throw new Error('two options');
    const story = mortgageStory({ ...MORTGAGE, options: [{ ...shorter, bar: null }, lower] }, 6);
    expect(story).toContain('no return makes investing equal to a shorter loan');
    expect(story).toContain('₪9,251.00 less than the second');
  });

  it('compares the tracks, and names the one investing needs the most against', async () => {
    const user = userEvent.setup();
    stubApi({ ...LEDGER, [PATH]: { body: MORTGAGE } });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    await user.click(press('Run'));
    const table = 'Which track to repay first';
    expect(
      await screen.findByText(
        'Track 3: variable rate, CPI-linked is the hardest to beat: investing needs 5.90% a year against it.',
      ),
    ).toBeVisible();
    expect(screen.getByRole('columnheader', { name: /3\.25%, as assumed/ })).toBeVisible();
    expect(cells(table, /^Track 2/)).toEqual([
      'Track 2: prime',
      '₪100,000.00',
      '₪60.00',
      '4.10%',
      '5.30%',
      '6.50%',
    ]);
    await user.selectOptions(screen.getByLabelText('Investing against'), 'Repay and lower');
    expect(cells(table, /^Track 2/).slice(3)).toEqual(['4.06%', '5.26%', '6.46%']);
    // Said of a linked variable track alone (MG5).
    const estimate =
      /follows the real yield of bonds: over five years its average has moved by about 0.04 points/;
    expect(screen.getByText(estimate)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Remove track 3' }));
    await user.click(press('Run'));
    await waitFor(() => {
      expect(screen.queryByText(estimate)).toBeNull();
    });
  });

  it('moves the loan to every start, and drops the answer when what it was asked changes', async () => {
    const user = userEvent.setup();
    const sent: (MortgageSweepRequest & { market?: MortgageMix })[] = [];
    const keep = (init: RequestInit | undefined) => {
      sent.push(JSON.parse(init?.body as string) as MortgageSweepRequest);
    };
    const mix = [{ symbol: 'SPY', weight_pct: 100, parts: [] }];
    stubApi({
      ...LEDGER,
      [PATH]: { body: MORTGAGE },
      ...jobRoutes(
        '/api/planner/mortgage/history/job',
        '/api/planner/mortgage/history/jobs',
        HISTORY,
        keep,
      ),
      ...jobRoutes(
        '/api/ledger/mortgage-history/job',
        '/api/ledger/mortgage-history/jobs',
        { ...HISTORY, since: '2000-01-03', mix },
        keep,
      ),
    });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    await user.click(press('Run'));
    await user.selectOptions(await screen.findByLabelText('A start every'), '3 months');
    await user.click(press('Run every start'));
    // No start of the loan's own 20 years: the shortest there is.
    expect(await screen.findByText(/^Of 6 loans of 5 years in history/)).toHaveTextContent(
      'investing left more than a shorter loan in 100.00%; a tenth of them ended below +₪10,000.00. There is no history for 20 years.',
    );
    const asked = sent[0];
    expect(asked).toMatchObject({ step_months: 3, first_start: null, follow_rates: true });
    expect(asked?.market?.assets.map((a) => a.symbol)).toEqual(['SPY']);
    expect(asked?.market).not.toHaveProperty('deposits');

    await user.selectOptions(screen.getByLabelText('Loans of'), '10 years');
    const all = () => screen.getByText(/^All the starts:/, { selector: 'p' }).textContent;
    expect(all()).toContain('66.67% of the starts are at');
    expect(screen.getAllByText(/of the starts are/)).toHaveLength(4);
    expect(cells('Every length', /^10 years/)).toEqual([
      '10 years',
      '9',
      '1.79',
      '66.67%',
      '−₪17,000.00',
      '+₪15,000.00',
      '+₪47,000.00',
    ]);
    expect(cells('Every length', /^20 years \(yours\)/).slice(1, 4)).toEqual(['0', '—', '—']);
    // In points a start that nothing makes equal is left out.
    await user.selectOptions(screen.getByLabelText('Against', { exact: true }), 'Repay and lower');
    await user.selectOptions(
      screen.getByLabelText('Measured in'),
      'Yearly return above the needed one, in points',
    );
    expect(cells('Every length', /^10 years/)[3]).toBe('50.00%');

    await user.selectOptions(screen.getByLabelText('The money goes into'), 'Today’s portfolio');
    expect(screen.queryByRole('table', { name: 'Every length' })).toBeNull();
    await user.click(press('Run every start'));
    expect(await screen.findByRole('table', { name: 'The portfolio of the sweep' })).toBeVisible();
    expect(sent[1]).not.toHaveProperty('market');
    expect(sent[1]).not.toHaveProperty('account_id');
    // The portfolio may have changed since: the same can be run again.
    await user.click(press('Run every start'));
    await waitFor(() => {
      expect(sent).toHaveLength(3);
    });
    expect(sent[2]).toEqual(sent[1]);
    // What was looked at stays.
    expect(await screen.findByLabelText('Loans of')).toHaveDisplayValue('10 years');
    expect(screen.getByLabelText('Against', { exact: true })).toHaveDisplayValue('Repay and lower');
    // Refused now: what it was before is not left under the reason.
    stubApi({
      ...LEDGER,
      '/api/ledger/mortgage-history/job': () =>
        jsonResponse({ status: 422, title: 'Refused', detail: 'No security has prices' }, 422),
    });
    await user.click(press('Run every start'));
    expect(await screen.findByText(/No security has prices/)).toBeVisible();
    expect(screen.queryByRole('table', { name: 'The portfolio of the sweep' })).toBeNull();
  });
});

describe('PlannerMortgage, refinancing', () => {
  it('says that the new loan has equal payments where the old one has not', async () => {
    const user = userEvent.setup();
    stubApi(LEDGER);
    useMortgageStore.setState({ mode: 'refinance' });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    const equal = 'The new loan has equal payments from its first month.';
    expect(screen.queryByText(equal)).toBeNull();
    await user.selectOptions(screen.getByLabelText('Track 1 repayment'), 'balloon');
    expect(screen.getByText(equal)).toBeVisible();
  });

  it('sends the offers typed, shows the tracks, the rate that decides and the later days', async () => {
    const user = userEvent.setup();
    const sent: RefinanceRequest[] = [];
    stubApi({
      ...LEDGER,
      [PATH]: { body: MORTGAGE },
      [`${PATH}/refinance`]: (_url, init) => {
        sent.push(JSON.parse(init?.body as string) as RefinanceRequest);
        return jsonResponse(REFINANCED);
      },
    });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    await user.click(press('Run'));
    await screen.findByRole('table', { name: 'The three ways' });

    await user.click(screen.getByRole('radio', { name: 'Refinance' }));
    expect(screen.getByRole('heading', { name: 'Planner: refinance the mortgage' })).toBeVisible();
    expect(screen.queryByLabelText('Tax on the real gain %')).toBeNull();
    expect(screen.queryByRole('table', { name: 'The three ways' })).toBeNull();
    await user.selectOptions(screen.getByLabelText('Track 1 new rate'), 'Typed');
    await user.clear(screen.getByLabelText('Track 1 new rate %'));
    await user.type(screen.getByLabelText('Track 1 new rate %'), '3.5');
    await user.click(screen.getByLabelText('Refinance Track 3: variable rate, CPI-linked'));
    expect(screen.queryByLabelText('Track 3 new rate')).toBeNull();
    await user.click(press('Run'));

    expect(await screen.findByText(/^Refinancing gains ₪18,000\.00/)).toBeVisible();
    expect(sent.map((r) => r.new.map((n) => n && n.rate_pct))).toEqual([[3.5, null, null]]);
    expect(sent[0]?.new[2]).toBeNull();
    expect(cells('The whole loan', /^That is back after/)).toEqual([
      'That is back after',
      '—',
      '98 months',
    ]);
    expect(cells('Track by track', /^Track 2/).slice(1, 4)).toEqual([
      'Prime −0.50%',
      'Prime −0.45%',
      'Prime −0.50%',
    ]);
    // The parts of a track, and of them all, add up to its gain.
    expect(cells('Where the gain comes from', /^Gained/).slice(1)).toEqual([
      '+₪18,962.00',
      '−₪962.00',
      '+₪18,000.00',
    ]);
    // A rate that changes today is told in today's row too.
    expect(cells('Now, or later', /^31\/12\/2026/).slice(1, 3)).toEqual(['20.00%', 'Track 2']);
    expect(cells('Now, or later', /^31\/12\/2027/).slice(1)).toEqual([
      '30.00%',
      'Track 3',
      '₪15,452.00',
      '+₪19,100.00',
      '+0.03 points',
    ]);
    expect(screen.getByText(/^Other costs are ₪0 here/)).toBeVisible();
    expect(
      screen.getByRole('img', { name: /^Refinancing minus staying by new rate/ }),
    ).toBeVisible();
    await user.selectOptions(screen.getByLabelText('The new rate of'), 'Track 2: prime');
    expect(
      screen.getByRole('img', { name: /^Refinancing minus staying by new spread on prime/ }),
    ).toBeVisible();

    // Each mode keeps its answer.
    await user.click(screen.getByRole('radio', { name: 'Repay or invest' }));
    expect(screen.getByRole('table', { name: 'The three ways' })).toBeVisible();
    expect(screen.queryByRole('table', { name: 'Track by track' })).toBeNull();
  });

  it('runs a track over every month, and drops the answer with its run', async () => {
    const user = userEvent.setup();
    const asked: unknown[] = [];
    stubApi({
      ...LEDGER,
      [`${PATH}/refinance`]: { body: REFINANCED },
      [`${PATH}/refinance/history`]: (_url, init) => {
        asked.push((JSON.parse(init?.body as string) as { track: number }).track);
        if (asked.length === 1) return jsonResponse({ detail: 'Not now' }, 500);
        return jsonResponse(REFINANCE_HISTORY);
      },
    });
    useMortgageStore.setState({ mode: 'refinance' });
    renderWithQuery(<PlannerMortgage hidden={false} />);
    await user.click(press('Run'));
    const history = await screen.findByRole('region', { name: 'Every month in history' });
    // Prime has no discounting, so nothing to sweep.
    expect(
      within(within(history).getByLabelText('Refinanced in history'))
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['Track 1: fixed rate, unlinked', 'Track 3: variable rate, CPI-linked']);
    await user.click(press('Run every month'));
    // A server that did not answer is asked again by the same button.
    expect(await within(history).findByRole('alert')).toHaveTextContent('Not now');
    await user.click(press('Run every month'));
    expect(
      await screen.findByText(/^Of 3 loans refinanced after 5 years, 66\.67% gained/),
    ).toBeVisible();
    // Its button is gone: the keyboard goes on from the answer.
    expect(history).toHaveFocus();
    expect(cells('By the years until it', /^5 years/).slice(1, 4)).toEqual(['3', '1.20', '66.67%']);
    await user.selectOptions(screen.getByLabelText('Refinanced after'), '1 year');
    expect(screen.getByText(/^2 loans taken from 30\/04\/2013/)).toBeVisible();

    await user.selectOptions(
      screen.getByLabelText('Refinanced in history'),
      'Track 3: variable rate, CPI-linked',
    );
    expect(screen.queryByRole('table', { name: 'By the years until it' })).toBeNull();
    await user.click(press('Run every month'));
    await screen.findByRole('table', { name: 'By the years until it' });
    expect(asked).toEqual([0, 0, 2]);
  });
});
