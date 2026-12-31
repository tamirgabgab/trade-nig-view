import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { TaxPresets } from '../api/planner.ts';
import { DEFAULT_HOME, sanitizeHome, usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import {
  DEFAULT_FORM,
  readSame,
  sanitizePersisted,
  usePlannerStore,
} from '../store/plannerStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { SCENARIO_RESULT, SIMULATION_RESULT, STUDY_RESULT } from '../test/plannerCompareBody.ts';
import { TAX_PRESETS } from '../test/plannerHomeBody.ts';
import { jobRoutes, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PlannerCompare } from './PlannerCompare.tsx';
import { captureScenario } from './scenarioState.ts';

beforeEach(() => {
  usePlannerStore.setState({ ...sanitizePersisted(null) });
  usePlannerHomeStore.setState({ ...sanitizeHome(null) });
});
afterEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

const body = (init: RequestInit | undefined): unknown =>
  JSON.parse(typeof init?.body === 'string' ? init.body : '{}');
const SCENARIO_PRESETS = TAX_PRESETS as TaxPresets;
const ASSET = { symbol: 'SPY', weight: 100, currency: 'USD' as const, dividendYield: 0 };
const card = (label: string) => screen.getByText(label, { selector: 'dt' }).parentElement;

describe('PlannerCompare', () => {
  it('compares the two tabs’ plan once the tax tables are there', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': (_url, init) => {
        sent.push(body(init));
        return jsonResponse(SCENARIO_RESULT);
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const compare = screen.getByRole('button', { name: 'Compare' });
    expect(compare).toBeDisabled();
    await screen.findByText(/^Set each option in the Market and the Apartment tabs/);
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(compare);

    expect(
      await screen.findByRole('heading', {
        name: 'Apartment against market: 15/01/2015 to 15/01/2025',
      }),
    ).toBeInTheDocument();
    expect(card('Put in by each')).toHaveTextContent('₪900,000.00');
    expect(card('Apartment: worth at the end')).toHaveTextContent('₪2,100,000.00');
    expect(card('Apartment minus market')).toHaveTextContent('−₪400,000.00');
    expect(card('Market: yearly return')).toHaveTextContent('12.07%');
    expect(card('Market: net worth averaged over time')).toHaveTextContent('₪1,400,000.00');
    // The breakeven values: one without a root, and the rent as shekels a month.
    expect(card('Apartment appreciation')).toHaveTextContent('6.25% a year');
    expect(card('Mortgage rates')).toHaveTextContent('None in range');
    expect(card('Mortgage rates')).toHaveTextContent('Market ahead from −10.00 to +30.00');
    expect(card('Rent')).toHaveTextContent('₪8,250.00 a month');
    // The price with its loan at the solution, and an equity at which nothing changes the leader.
    expect(card('Apartment price')).toHaveTextContent('₪1,200,000.00');
    expect(card('Apartment price')).toHaveTextContent('A loan of 50.00% of the price');
    expect(card('Equity')).toHaveTextContent('None in range');
    expect(card('Equity')).toHaveTextContent('Market ahead from ₪0.00 to ₪1,500,000.00');
    expect(screen.getByText('After the last published CPI it is held flat')).toBeVisible();
    expect(screen.queryByRole('table', { name: 'Win map' })).not.toBeInTheDocument();
    // What the answer depends on: the apartment's return by source, adding up to it.
    const cells = (table: string, label: string) =>
      within(
        within(screen.getByRole('table', { name: table }))
          .getByText(label)
          .closest('tr') ?? document.body,
      )
        .getAllByRole('cell')
        .map((cell) => cell.textContent);
    expect(cells('Apartment return', 'Appreciation')).toEqual(['Appreciation', '+4.10']);
    expect(cells('Apartment return', 'Costs and taxes')).toEqual(['Costs and taxes', '−2.09']);
    expect(cells('Apartment return', 'The apartment’s yearly return')).toEqual([
      'The apartment’s yearly return',
      '9.91%',
    ]);
    expect(screen.getByRole('table', { name: 'Sensitivity' })).toBeVisible();
    expect(card('Leads at the end')).toHaveTextContent('Market');
    expect(card('Stays ahead from')).toHaveTextContent('Month 120');
    expect(card('Exit months apartment leads')).toHaveTextContent('33.33%');
    expect(
      screen.getByRole('img', { name: 'End value by exit month: Apartment and Market' }),
    ).toBeVisible();
    // Both options' net worth along the plan, a line each, with its CSV.
    const worth = screen.getByRole('img', {
      name: 'Net worth along the plan: Apartment and Market',
    });
    expect(worth.querySelectorAll('polyline')).toHaveLength(2);
    expect(screen.getByRole('button', { name: 'Download CSV: net worth' })).toBeInTheDocument();
    expect(cells('Liquidity', 'Cash at once')).toEqual(['Cash at once', '₪0.00', '₪2,500,000.00']);
    expect(cells('Liquidity', 'Apartment, forced sale at −10.00%')).toEqual([
      'Apartment, forced sale at −10.00%',
      '₪1,900,000.00',
      '—',
    ]);
    expect(card('Dwelling prices and the market')).toHaveTextContent('0.12');
    // The years behind the correlation, its interval and the exit step are on the page itself.
    expect(screen.getByText(/^An exit is checked every 40 months/)).toHaveTextContent(
      /over 30 years; its 95% interval is −0.25 to 0.46/,
    );
    expect(screen.getByText(/add up to the return, to the rounding shown/)).toBeVisible();
    // A later edit of the apartment's rent does not rescale the result that is on screen.
    act(() => {
      usePlannerHomeStore.getState().update({ rent: { ...DEFAULT_HOME.rent, monthly: 9_000 } });
    });
    expect(card('Rent')).toHaveTextContent('₪8,250.00 a month');
    expect(sent).toHaveLength(1);
    expect(sent[0]).toMatchObject({
      x: {
        home: { start: '2015-01-15', price: 2_000_000 },
        market: { assets: [{ symbol: 'SPY' }] },
      },
      y: { market: { assets: [{ symbol: 'SPY' }] } },
      end: '2025-01-15',
      forced_discount_pct: 10,
    });
  });

  it('marks its results by the settings it reads, and holds Run again as the form does (UI1)', async () => {
    const user = userEvent.setup();
    const sent: { x: { market: { taxes: { losses: { set_off: boolean } } } } }[] = [];
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': (_url, init) => {
        sent.push(body(init) as (typeof sent)[number]);
        return jsonResponse(SCENARIO_RESULT);
      },
    });
    renderWithQuery(
      <div role="tabpanel">
        <PlannerCompare hidden={false} />
      </div>,
    );
    const compare = screen.getByRole('button', { name: 'Compare' });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(compare);
    await screen.findByText('Put in by each');
    const stale = 'The inputs changed since this run.';
    expect(screen.queryByText(stale)).toBeNull();

    // Settings › Tax, open over the tab: the request it would send is another.
    const { planner } = useSettingsStore.getState();
    act(() => {
      useSettingsStore.setState({
        planner: { ...planner, losses: { ...planner.losses, set_off: !planner.losses.set_off } },
      });
    });
    expect(screen.getByText(stale)).toBeVisible();
    // A refused value holds the button, on its own field.
    const discount = screen.getByLabelText(/^Forced sale discount/);
    await user.clear(discount);
    await user.type(discount, '-5');
    await user.tab();
    await user.click(screen.getByRole('button', { name: 'Run again' }));
    expect(discount).toHaveFocus();
    expect(sent).toHaveLength(1);
    await user.keyboard('{Escape}');
    // A day missing: it waits, and does not say that it runs.
    const { end } = usePlannerHomeStore.getState().home;
    act(() => {
      usePlannerHomeStore.getState().update({ end: '' });
    });
    expect(screen.getByRole('button', { name: 'Run again' })).toBeDisabled();
    act(() => {
      usePlannerHomeStore.getState().update({ end });
    });
    await user.click(screen.getByRole('button', { name: 'Run again' }));
    await vi.waitFor(() => {
      expect(screen.queryByText(stale)).toBeNull();
    });
    expect(sent.map((s) => s.x.market.taxes.losses.set_off)).toEqual([
      planner.losses.set_off,
      !planner.losses.set_off,
    ]);
  });

  it('runs history with the range, the step and the rates switch, and shows the win map', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      '/api/planner/study': (_url, init) => {
        sent.push(body(init));
        return jsonResponse(STUDY_RESULT);
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const history = screen.getByRole('button', { name: 'Run history' });
    await vi.waitFor(() => {
      expect(history).toBeEnabled();
    });
    await user.type(screen.getByLabelText('First start'), '01012002');
    await user.selectOptions(screen.getByLabelText('A start every'), '3');
    await user.click(screen.getByRole('checkbox', { name: /^Move the tracks’ rates/ }));
    await user.click(screen.getByRole('checkbox', { name: 'Option A: its own market deposits' }));
    await user.click(history);

    expect(
      await screen.findByRole('heading', { name: 'History: 3 starts, 15/01/2002 to 15/03/2002' }),
    ).toBeInTheDocument();
    expect(sent[0]).toMatchObject({
      first_start: '2002-01-01',
      last_start: null,
      step_months: 3,
      follow_rates: false,
      horizons_years: [5, 10, 15, 20, 25, 30],
      x: { market: { deposits: [{ date: '2015-01-02' }] } },
    });
    // The apartment's side is named for its account, in the cards and in the map.
    expect(card('P(apartment and account > market)')).toHaveTextContent('33.33%');
    expect(card('Independent terms, about')).toHaveTextContent('1.0');
    expect(card('Median difference')).toHaveTextContent('−₪120,000.00');
    expect(
      screen.getByText('Earlier starts cannot run: AAPL has no data before 24/12/2001.'),
    ).toBeVisible();
    expect(screen.queryByText(/^Later starts cannot run/)).not.toBeInTheDocument();
    const map = screen.getByRole('table', { name: 'Win map' });
    expect(within(map).getAllByRole('row')).toHaveLength(3);
    expect(card('Apartment and account: worth at the end')).toHaveTextContent('₪2,100,000.00');
  });

  it('runs a Simulate below Settings’ threshold in the request, with no progress or Cancel', async () => {
    const user = userEvent.setup();
    useSettingsStore.setState({
      planner: { ...useSettingsStore.getState().planner, background_from_worlds: 5000 },
    });
    let answer: (response: Response) => void = () => undefined;
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      '/api/planner/simulate': () =>
        new Promise<Response>((resolve) => {
          answer = resolve;
        }),
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const simulate = screen.getByRole('button', { name: 'Simulate' });
    await vi.waitFor(() => {
      expect(simulate).toBeEnabled();
    });
    await user.click(simulate);
    expect(await screen.findByRole('button', { name: 'Simulating…' })).toBeDisabled();
    // Nothing runs in the background, so nothing to watch or cancel.
    expect(screen.queryByRole('button', { name: 'Cancel' })).toBeNull();
    answer(
      new Response(JSON.stringify(SIMULATION_RESULT), {
        headers: { 'Content-Type': 'application/json' },
      }),
    );
    expect(
      await screen.findByRole('heading', { name: /^Simulation: 4 worlds/ }),
    ).toBeInTheDocument();
  });

  it('opens the Measure on the objective after a run at the end value', async () => {
    const user = userEvent.setup();
    let result: unknown = SIMULATION_RESULT;
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      ...jobRoutes('/api/planner/simulate/job', '/api/planner/simulate/jobs', null),
      '/api/planner/simulate/jobs/job': () => jsonResponse(result),
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const simulate = screen.getByRole('button', { name: 'Simulate' });
    await vi.waitFor(() => {
      expect(simulate).toBeEnabled();
    });
    await user.click(simulate);
    await vi.waitFor(() => {
      expect(screen.getByRole('combobox', { name: 'Measure' })).toHaveValue('wealth_real');
    });
    result = {
      ...SIMULATION_RESULT,
      objective: { ...SIMULATION_RESULT.objective, kind: 'average' },
    };
    await user.click(simulate);
    await vi.waitFor(() => {
      expect(screen.getByRole('combobox', { name: 'Measure' })).toHaveValue('objective');
    });
  });

  it('simulates with the form’s settings and shows the distribution', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      ...jobRoutes(
        '/api/planner/simulate/job',
        '/api/planner/simulate/jobs',
        SIMULATION_RESULT,
        (init) => sent.push(body(init)),
      ),
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const simulate = screen.getByRole('button', { name: 'Simulate' });
    await vi.waitFor(() => {
      expect(simulate).toBeEnabled();
    });
    // Both methods cut what is historical in blocks; a Monte Carlo adds a market model.
    expect(screen.getByRole('spinbutton', { name: 'Block length (months)' })).toBeVisible();
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Simulation method' }),
      'monte_carlo',
    );
    expect(screen.getByRole('spinbutton', { name: 'Block length (months)' })).toBeVisible();
    const mean = screen.getByRole('spinbutton', { name: 'Market mean % a year' });
    expect(mean).toBeDisabled();
    await user.click(screen.getByRole('checkbox', { name: /^Estimate the market/ }));
    expect(mean).toBeEnabled();
    await user.click(simulate);

    expect(
      await screen.findByRole('heading', { name: 'Simulation: 4 worlds, block bootstrap' }),
    ).toBeInTheDocument();
    expect(sent[0]).toMatchObject({
      method: 'monte_carlo',
      runs: 1000,
      market_mean_pct: 7,
      market_sd_pct: 16,
      income: null,
      x: { home: { start: '2015-01-15' } },
      end: '2025-01-15',
    });
    expect(screen.getByRole('slider', { name: 'Lower bound a' })).toBeVisible();
    expect(screen.getByRole('table', { name: 'Risk' })).toBeVisible();
    // An estimated market fills the two fields, ready to be edited.
    await user.click(screen.getByRole('checkbox', { name: /^Estimate the market/ }));
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      ...jobRoutes('/api/planner/simulate/job', '/api/planner/simulate/jobs', {
        ...SIMULATION_RESULT,
        market: { mean: 0.0912, sd: 0.1834, estimated: true },
      }),
    });
    await user.click(simulate);
    await vi.waitFor(() => {
      expect(mean).toHaveValue(9.12);
    });
    expect(screen.getByRole('spinbutton', { name: 'Market volatility % a year' })).toHaveValue(
      18.34,
    );
    expect(mean).toBeDisabled();
    // The plan as entered is shown with it; a plain Compare afterwards drops the simulation.
    expect(card('Put in by each')).toHaveTextContent('₪900,000.00');
    await user.click(screen.getByRole('button', { name: 'Compare' }));
    await vi.waitFor(() => {
      expect(screen.queryByRole('table', { name: 'Risk' })).not.toBeInTheDocument();
    });
  });

  it('says why an apartment bought with nothing down has no return to share out', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: { ...SCENARIO_RESULT, decomposition: null, correlation: null } },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const compare = screen.getByRole('button', { name: 'Compare' });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(compare);
    expect(await screen.findByText(/cannot be shared between its sources/)).toBeVisible();
    expect(screen.queryByRole('table', { name: 'Apartment return' })).not.toBeInTheDocument();
    expect(screen.queryByText('Dwelling prices and the market')).not.toBeInTheDocument();
    expect(screen.getByText(/^An exit is checked every 40 months/)).not.toHaveTextContent(
      'correlation',
    );
  });

  it('reports a response without what the page needs, instead of breaking on it', async () => {
    const user = userEvent.setup();
    // An undefined field is not sent: the body an older backend would give.
    const older = { ...SCENARIO_RESULT, lead: undefined };
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: older },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const compare = screen.getByRole('button', { name: 'Compare' });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(compare);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Unexpected /api/planner/run response',
    );
  });

  it('compares two apartments when both options contain one, each from its own form', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    usePlannerStore.setState({ same: readSame(false) });
    usePlannerHomeStore.setState({ other: { ...DEFAULT_HOME, price: 3_000_000 } });
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': (_url, init) => {
        sent.push(body(init));
        return jsonResponse(SCENARIO_RESULT);
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const compare = screen.getByRole('button', { name: 'Compare' });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    // Option A is the apartment and option B the same money in the market, until told otherwise.
    const box = (name: string) => screen.getByRole('checkbox', { name });
    expect(
      ['Option A: apartment', 'Option A: its own market deposits', 'Option B: apartment'].map(
        (name) => (box(name) as HTMLInputElement).checked,
      ),
    ).toEqual([true, false, false]);
    await user.click(box('Option B: apartment'));
    await user.click(compare);
    expect(
      await screen.findByRole('heading', {
        name: 'Apartment A against apartment B: 15/01/2015 to 15/01/2025',
      }),
    ).toBeInTheDocument();
    expect(sent[0]).toMatchObject({
      x: { home: { price: 2_000_000 } },
      y: { home: { price: 3_000_000 }, market: { assets: [{ symbol: 'SPY' }] } },
    });
    expect(card('Apartment A: worth at the end')).toHaveTextContent('₪2,100,000.00');
    expect(usePlannerStore.getState().contents.b.home).toBe(true);
    // Each apartment is sold on its own "Sold on": another day of the month runs too (K4).
    expect(sent[0]).toMatchObject({
      x: { sold_on: DEFAULT_HOME.end },
      y: { sold_on: DEFAULT_HOME.end },
    });
    act(() => {
      usePlannerHomeStore.setState({ other: { ...DEFAULT_HOME, start: '2016-03-20' } });
    });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(compare).toBeEnabled();
  });

  it('reads option B from option A’s forms while the two are the same, however A changed', async () => {
    const user = userEvent.setup();
    const sent: { y: { home: Record<string, unknown>; market: Record<string, unknown> } }[] = [];
    // Forms of option B left from an earlier time apart: they must not be read.
    usePlannerStore.setState({
      other: { ...DEFAULT_FORM, assets: [{ ...ASSET, symbol: 'OLD' }] },
    });
    usePlannerHomeStore.setState({ other: { ...DEFAULT_HOME, price: 9_999_999 } });
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': (_url, init) => {
        sent.push(body(init) as (typeof sent)[number]);
        return jsonResponse(SCENARIO_RESULT);
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const compare = screen.getByRole('button', { name: 'Compare' });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(screen.getByRole('checkbox', { name: 'Option B: apartment' }));
    const run = async () => {
      await user.click(compare);
      await vi.waitFor(() => {
        expect(compare).toBeEnabled();
      });
      return sent.at(-1)?.y;
    };
    // A field edited, in each tab.
    act(() => {
      usePlannerStore.getState().update({ assets: [{ ...ASSET, symbol: 'QQQ' }] });
      usePlannerHomeStore.getState().update({ price: 2_500_000 });
    });
    expect(await run()).toMatchObject({
      home: { price: 2_500_000 },
      market: { assets: [{ symbol: 'QQQ' }] },
    });
    // A tax table saved under a name and chosen.
    act(() => {
      usePlannerHomeStore.getState().savePurchaseTax('Mine', [{ up_to: null, rate_pct: 6 }]);
    });
    expect((await run())?.home['purchase']).toMatchObject({
      tax_brackets: [{ up_to: null, rate_pct: 6 }],
    });
    // The forms reset.
    act(() => {
      usePlannerStore.getState().reset();
      usePlannerHomeStore.getState().reset();
    });
    expect(await run()).toMatchObject({
      home: { price: DEFAULT_HOME.price },
      market: { assets: [{ symbol: 'SPY' }] },
    });
    expect(sent).toHaveLength(3);
  });

  it('runs the comparison again when a saved scenario is loaded', async () => {
    const user = userEvent.setup();
    const sent: { home?: { price?: number } }[] = [];
    // A scenario saved with another price; the page starts from the defaults.
    usePlannerStore.getState().update({ assets: [ASSET] });
    usePlannerHomeStore.getState().update({ price: 4_444_444 });
    const state = captureScenario(SCENARIO_PRESETS);
    usePlannerStore.setState({ ...sanitizePersisted(null) });
    usePlannerHomeStore.setState({ ...sanitizeHome(null) });
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': (_url, init) => {
        sent.push((body(init) as { x: { home?: { price?: number } } }).x);
        return jsonResponse(SCENARIO_RESULT);
      },
      '/api/planner/scenarios': {
        body: { scenarios: [{ name: 'Haifa', revision: 1, updated_at: '2026-11-26T10:00:00Z' }] },
      },
      '/api/planner/scenarios/Haifa': {
        body: { name: 'Haifa', revision: 1, updated_at: '2026-11-26T10:00:00Z', state },
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    await user.selectOptions(
      await screen.findByRole('combobox', { name: 'Saved scenario' }),
      'Haifa',
    );
    await user.click(screen.getByRole('button', { name: 'Load scenario' }));
    // No click on Compare: the loaded plan is compared by itself, with its own price.
    await vi.waitFor(() => {
      expect(sent).toHaveLength(1);
    });
    expect(sent[0]?.home?.price).toBe(4_444_444);
    expect(await screen.findByRole('heading', { name: /against/ })).toBeInTheDocument();
  });

  it('runs a loaded scenario only after a comparison still going ends', async () => {
    const user = userEvent.setup();
    const sent: { home?: { price?: number } }[] = [];
    let release: () => void = () => undefined;
    const first = new Promise<void>((resolve) => {
      release = resolve;
    });
    usePlannerStore.getState().update({ assets: [ASSET] });
    usePlannerHomeStore.getState().update({ price: 4_444_444 });
    const state = captureScenario(SCENARIO_PRESETS);
    usePlannerHomeStore.setState({ ...sanitizeHome(null) });
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': async (_url, init) => {
        sent.push((body(init) as { x: { home?: { price?: number } } }).x);
        if (sent.length === 1) await first;
        return jsonResponse(SCENARIO_RESULT);
      },
      '/api/planner/scenarios': {
        body: { scenarios: [{ name: 'Haifa', revision: 1, updated_at: '2026-11-26T10:00:00Z' }] },
      },
      '/api/planner/scenarios/Haifa': {
        body: { name: 'Haifa', revision: 1, updated_at: '2026-11-26T10:00:00Z', state },
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const compare = screen.getByRole('button', { name: 'Compare' });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(compare);
    await user.selectOptions(
      await screen.findByRole('combobox', { name: 'Saved scenario' }),
      'Haifa',
    );
    await user.click(screen.getByRole('button', { name: 'Load scenario' }));
    await screen.findByText('Loaded “Haifa”');
    expect(sent).toHaveLength(1); // the first comparison is still going
    release();
    await vi.waitFor(() => {
      expect(sent).toHaveLength(2);
    });
    expect(sent[1]?.home?.price).toBe(4_444_444);
  });

  it('says what each option holds and lists the inputs that differ (UX7)', async () => {
    const user = userEvent.setup();
    stubApi({ '/api/planner/tax-presets': { body: TAX_PRESETS } });
    usePlannerStore.setState({
      same: readSame(false),
      other: { ...DEFAULT_FORM, end: '2030-01-02' },
    });
    usePlannerHomeStore.setState({ other: { ...DEFAULT_HOME, price: 3_000_000 } });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const line = (option: string) => screen.getByText(option, { selector: 'dt' }).nextSibling;
    expect(line('Option A')).toHaveTextContent(/^an apartment of ₪[\d,]+\.00 with ₪/);
    expect(line('Option B')).toHaveTextContent(/^the mix SPY 100\.00%$/);
    await user.click(screen.getByText('2 inputs differ'));
    const table = screen.getByRole('table', { name: 'Inputs that differ' });
    expect(within(table).getByRole('row', { name: /market › end/ })).toHaveTextContent(
      '02/01/202502/01/2030',
    );
    expect(within(table).getByRole('row', { name: /apartment › price/ })).toHaveTextContent(
      '3,000,000',
    );
  });

  it('shows why a comparison cannot run and drops the earlier results', async () => {
    const user = userEvent.setup();
    let fail = false;
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': () =>
        fail
          ? jsonResponse({ detail: 'SPY has no data before 2021-02-22', status: 422 }, 422)
          : jsonResponse(SCENARIO_RESULT),
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const compare = screen.getByRole('button', { name: 'Compare' });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(compare);
    await screen.findByRole('heading', { name: 'Breakeven values' });
    fail = true;
    await user.click(compare);
    expect(await screen.findByRole('alert')).toHaveTextContent('SPY has no data before');
    expect(screen.queryByRole('heading', { name: 'Breakeven values' })).not.toBeInTheDocument();
  });
});

describe('PlannerCompare with three options (TY7)', () => {
  const RUN_Z = { ...SCENARIO_RESULT.x, wealth: 2_300_000 };
  const THREE = {
    ...SCENARIO_RESULT,
    options: [...SCENARIO_RESULT.options, RUN_Z],
    objective: { ...SCENARIO_RESULT.objective, all: [1_800_000, 2_100_000, 2_000_000] },
  };

  it('ranks every option, runs another pair once and brings a pair already run back', async () => {
    const user = userEvent.setup();
    const sent: { more: unknown[]; pair: number[] }[] = [];
    usePlannerStore.getState().setCount(3);
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': (_url, init) => {
        sent.push(body(init) as { more: unknown[]; pair: number[] });
        return jsonResponse(THREE);
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    expect(screen.getByRole('heading', { name: 'Planner: compare three options' })).toBeVisible();
    const compare = screen.getByRole('button', { name: 'Compare' });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(compare);
    const ranked = await screen.findByRole('table', { name: 'Every option' });
    expect(within(ranked).getAllByRole('row')).toHaveLength(4);
    expect([sent[0]?.more.length, sent[0]?.pair]).toEqual([1, [0, 1]]);
    // The rent breakeven is the pair's: option C's apartment, outside the pair, adds no rent.
    expect(card('Rent')).toHaveTextContent(/^Rent₪8,250\.00 a month$/);

    const pair = screen.getByRole('combobox', { name: 'Pair to study' });
    await user.selectOptions(pair, 'Options A and C');
    await vi.waitFor(() => {
      expect(sent).toHaveLength(2);
    });
    expect(sent[1]?.pair).toEqual([0, 2]);
    expect(usePlannerStore.getState().compare.pair).toEqual(['a', 'c']);
    await vi.waitFor(() => {
      expect(pair).toBeEnabled();
    });
    // A and B were run: they come back without asking the server again.
    await user.selectOptions(pair, 'Options A and B');
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: 'Compare' })).toBeEnabled();
    });
    expect(sent).toHaveLength(2);
    // The button always asks afresh: the data may have moved.
    await user.click(compare);
    await vi.waitFor(() => {
      expect(sent).toHaveLength(3);
    });
  });
});

describe('PlannerCompare with a rate path', () => {
  it('runs the plan without it too, and shows both beside the scenario’s path', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    const scenario = { ...DEFAULT_FORM.inflation.scenario, on: true };
    usePlannerStore.getState().update({ inflation: { ...DEFAULT_FORM.inflation, scenario } });
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': (_url, init) => {
        const request = body(init) as { inflation: { scenario?: unknown } };
        sent.push(request.inflation.scenario ?? null);
        const without = request.inflation.scenario === null;
        return jsonResponse(
          without ? { ...SCENARIO_RESULT, difference: -150_000 } : SCENARIO_RESULT,
        );
      },
      '/api/planner/rates-path': {
        body: [
          { date: '2015-01-15', rate_pct: 4.5, cpi: 100, history_rate_pct: 0.1, history_cpi: 100 },
          {
            date: '2025-01-15',
            rate_pct: 4.5,
            cpi: 128,
            history_rate_pct: null,
            history_cpi: null,
          },
        ],
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const compare = screen.getByRole('button', { name: 'Compare' });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(compare);
    const table = await screen.findByRole('table', {
      name: 'Results with and without the rate path',
    });
    expect(sent).toEqual([{ steps: [{ month: 0, rate_pct: 4.5, inflation_pct: 2.5 }] }, null]);
    expect(within(table).getByText('Apartment minus market').closest('tr')).toHaveTextContent(
      'Apartment minus market−₪400,000.00−₪150,000.00',
    );
    expect(
      screen.getByText(/^Without the rate path: assumed inflation of 2.5% a year/),
    ).toBeVisible();
    expect(
      screen.getByRole('img', {
        name: 'Bank of Israel rate %: the scenario 4.50% on 15/01/2025',
      }),
    ).toBeVisible();
    expect(
      screen.getByRole('img', { name: /^CPI, 100 on the first day: the scenario 128.0/ }),
    ).toBeVisible();
  });

  it('keeps the comparison when the run without the scenario fails, with the reason', async () => {
    const user = userEvent.setup();
    const scenario = { ...DEFAULT_FORM.inflation.scenario, on: true };
    usePlannerStore.getState().update({
      inflation: { ...DEFAULT_FORM.inflation, mode: 'historical', scenario },
    });
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': (_url, init) =>
        (body(init) as { inflation: { scenario?: unknown } }).inflation.scenario === null
          ? jsonResponse({ detail: 'The historical CPI is used from 1994 on', status: 422 }, 422)
          : jsonResponse(SCENARIO_RESULT),
      '/api/planner/rates-path': { body: [] },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    const compare = screen.getByRole('button', { name: 'Compare' });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(compare);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Without the rate path: The historical CPI is used from 1994 on',
    );
    expect(screen.getByRole('heading', { name: 'Breakeven values' })).toBeVisible();
    expect(
      screen.queryByRole('table', { name: 'Results with and without the rate path' }),
    ).toBeNull();
  });
});

describe('PlannerCompare’s charts (TY8, TY9)', () => {
  const MAP = {
    appreciations: [0, 0.01],
    market_returns: [0.05],
    cells: [
      [
        { nominal: -100, real: -80, objective: null },
        { nominal: 100, real: 80, objective: null },
      ],
    ],
    line: [0.005],
    solutions: [[0.005]],
    objective: 'end_value',
    today: null,
    warnings: [],
    assumptions: ['Each point grows every apartment’s value at constant rates'],
  };
  const PATH = {
    paths: {
      x: [
        { date: '2015-01-15', worth: 700_000 },
        { date: '2025-01-15', worth: 1_500_000 },
      ],
      y: [
        { date: '2015-01-31', worth: 800_000 },
        { date: '2024-12-31', worth: 3_100_000 },
      ],
    },
    wealth: [1_400_000, 2_800_000],
  };
  const ready = async () => {
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: 'Compare' })).toBeEnabled();
    });
  };

  it('draws the map in the background once per plan, and keeps it for the plan shown', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      ...jobRoutes('/api/planner/map/job', '/api/planner/map/jobs', MAP, (init) =>
        sent.push(body(init)),
      ),
      '/api/planner/study': { body: STUDY_RESULT },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    await ready();
    await user.click(screen.getByRole('button', { name: 'Compare' }));
    // The waterfall is there with the run; the map waits for its button.
    expect(
      await screen.findByRole('img', {
        name: 'From the money put in to the end value: Apartment, Market',
      }),
    ).toBeVisible();
    expect(screen.queryByRole('img', { name: /^Breakeven map/ })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Draw the breakeven map' }));
    expect(await screen.findByRole('img', { name: /^Breakeven map/ })).toBeVisible();
    expect(sent[0]).toMatchObject({ x: { home: { start: '2015-01-15' } }, pair: [0, 1] });
    expect(screen.getByText(/^Each point grows every apartment/)).toBeVisible();
    // The same plan's map again: from the page, not the server.
    await user.click(screen.getByRole('button', { name: 'Draw the breakeven map' }));
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: 'Draw the breakeven map' })).toBeEnabled();
    });
    expect(sent).toHaveLength(1);
    // History runs on the same plan: its map stays on screen.
    await user.click(screen.getByRole('button', { name: 'Run history' }));
    expect(await screen.findByRole('img', { name: /^Net worth by month, real/ })).toBeVisible();
    expect(screen.getByRole('img', { name: /^Breakeven map/ })).toBeVisible();
  });

  it('keeps the comparison when the map fails, with the reason beside the map', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      '/api/planner/map/job': () =>
        jsonResponse(
          { title: 'Invalid plan', detail: 'The map needs an apartment in the pair', status: 422 },
          422,
        ),
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    await ready();
    await user.click(screen.getByRole('button', { name: 'Compare' }));
    await user.click(await screen.findByRole('button', { name: 'Draw the breakeven map' }));
    expect(await screen.findByText('The map needs an apartment in the pair')).toBeVisible();
    expect(card('Put in by each')).toHaveTextContent('₪900,000.00');
  });

  it('shows a clicked world’s paths, drawn with the seed it ran with, until Back', async () => {
    const user = userEvent.setup();
    const asked: unknown[] = [];
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      ...jobRoutes('/api/planner/simulate/job', '/api/planner/simulate/jobs', {
        ...SIMULATION_RESULT,
        used: { runs: 4, seed: 7, block_months: 12, inflation: { mode: 'historical' } },
      }),
      '/api/planner/simulate/world': (_url, init) => {
        asked.push(body(init));
        return jsonResponse(PATH);
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    await ready();
    await user.click(screen.getByRole('button', { name: 'Simulate' }));
    await user.click(await screen.findByLabelText('World 3'));
    expect(
      await screen.findByRole('heading', { name: 'Net worth along the plan: World 3' }),
    ).toBeVisible();
    expect(asked[0]).toMatchObject({ index: 2, seed: 7, runs: 4, block_months: 12 });
    const worth = screen.getByRole('img', {
      name: 'Net worth along the plan: Apartment and Market',
    });
    expect(worth.querySelector('polyline title')?.textContent).toBe(
      'Apartment: ₪1,500,000.00 on 15/01/2025',
    );
    // The cards are still the plan as typed.
    expect(card('Put in by each')).toHaveTextContent('₪900,000.00');
    await user.click(screen.getByRole('button', { name: 'Back to the plan as typed' }));
    expect(screen.getByRole('heading', { name: 'Net worth along the plan' })).toBeVisible();
    expect(worth.querySelector('polyline title')?.textContent).toBe(
      'Apartment: ₪2,300,000.00 on 15/01/2025',
    );
  });

  it('shows a clicked start’s paths from the history request that ran, and its failure', async () => {
    const user = userEvent.setup();
    const asked: unknown[] = [];
    let fail = false;
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      '/api/planner/study': { body: STUDY_RESULT },
      '/api/planner/study/window': (_url, init) => {
        asked.push(body(init));
        return fail
          ? jsonResponse(
              { title: 'Invalid plan', detail: 'No window starts there', status: 422 },
              422,
            )
          : jsonResponse(PATH);
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    await ready();
    await user.click(screen.getByRole('button', { name: 'Run history' }));
    await user.click(await screen.findByLabelText('The start of 15/02/2002'));
    expect(
      await screen.findByRole('heading', {
        name: 'Net worth along the plan: The start of 15/02/2002',
      }),
    ).toBeVisible();
    expect(asked[0]).toMatchObject({ start: '2002-02-15', step_months: 1, follow_rates: true });
    fail = true;
    await user.click(screen.getByLabelText('The start of 15/03/2002'));
    expect(await screen.findByText('No window starts there')).toBeVisible();
  });
});

describe('PlannerCompare’s clicks and map ask for the plan as it ran (TY8, TY9 review)', () => {
  // Settings filled the inflation the forms left out: the result's `used` says how.
  const RAN = { mode: 'assumed', mean_pct: 4.2, sd_pct: 0, persistence: 0, seed: null };
  const USED = { runs: 4, seed: 7, block_months: 12, inflation: RAN };
  const PATH = {
    paths: { x: [{ date: '2025-01-15', worth: 1 }], y: [{ date: '2025-01-15', worth: 2 }] },
    wealth: [1, 2],
  };
  const ready = async () => {
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: 'Compare' })).toBeEnabled();
    });
  };

  it('sends the inflation and the worlds the results ran with', async () => {
    const user = userEvent.setup();
    const asked: Record<string, unknown> = {};
    const keep = (name: string, answer: unknown) => (_url: URL, init: RequestInit | undefined) => {
      asked[name] = body(init);
      return jsonResponse(answer);
    };
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: { ...SCENARIO_RESULT, used: { inflation: RAN } } },
      '/api/planner/study': { body: { ...STUDY_RESULT, used: { inflation: RAN } } },
      ...jobRoutes('/api/planner/simulate/job', '/api/planner/simulate/jobs', {
        ...SIMULATION_RESULT,
        used: USED,
      }),
      '/api/planner/simulate/world': keep('world', PATH),
      '/api/planner/study/window': keep('window', PATH),
      '/api/planner/map/job': (_url, init) => {
        asked.map = body(init);
        return jsonResponse({ id: 'job', state: 'done', done_pct: 100, left_seconds: null });
      },
      '/api/planner/map/jobs/job': {
        body: {
          appreciations: [0],
          market_returns: [0],
          cells: [[{ nominal: 1, real: 1, objective: null }]],
          line: [null],
          solutions: [[]],
          objective: 'end_value',
          today: null,
          warnings: [],
          assumptions: [],
        },
      },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    await ready();
    await user.click(screen.getByRole('button', { name: 'Simulate' }));
    await user.click(await screen.findByLabelText('World 3'));
    await vi.waitFor(() => {
      expect(asked.world).toMatchObject({ inflation: RAN, runs: 4, seed: 7, block_months: 12 });
    });
    await user.click(screen.getByRole('button', { name: 'Draw the breakeven map' }));
    await vi.waitFor(() => {
      expect(asked.map).toMatchObject({ inflation: RAN });
    });
    await user.click(screen.getByRole('button', { name: 'Run history' }));
    await user.click(await screen.findByLabelText('The start of 15/02/2002'));
    await vi.waitFor(() => {
      expect(asked.window).toMatchObject({ inflation: RAN, start: '2002-02-15' });
    });
  });

  it('spreads the starts of history by a measure, as the simulation’s worlds', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      '/api/planner/study': { body: STUDY_RESULT },
    });
    renderWithQuery(<PlannerCompare hidden={false} />);
    await ready();
    await user.click(screen.getByRole('button', { name: 'Run history' }));
    expect(
      await screen.findByRole('heading', { name: 'Distribution over the starts' }),
    ).toBeVisible();
    // One sentence an option: a share, and no sampling error.
    const said = screen.getAllByText(/of the starts are/, { selector: 'p' });
    expect(said).toHaveLength(2);
    expect(said[0]).not.toHaveTextContent('interval');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Measure' }), 'xirr_real');
    // 2%, 2.8% and 2.2% beside 4.9%, 2.4% and 3.7%: the axis is in percent.
    const lower = screen.getByRole('slider', { name: 'Lower bound a' });
    expect(Number(lower.getAttribute('aria-valuenow'))).toBeCloseTo(2.25, 1);
  });

  it('drops a click still asked when new results come, or after Back', async () => {
    const user = userEvent.setup();
    const windows: ((value: Response) => void)[] = [];
    const studies: ((value: Response) => void)[] = [];
    let held = false;
    const answer = (value: unknown) =>
      new Response(JSON.stringify(value), { headers: { 'Content-Type': 'application/json' } });
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': { body: SCENARIO_RESULT },
      '/api/planner/study': () =>
        held
          ? new Promise<Response>((resolve) => {
              studies.push(resolve);
            })
          : Promise.resolve(answer(STUDY_RESULT)),
      '/api/planner/study/window': () =>
        new Promise<Response>((resolve) => {
          windows.push(resolve);
        }),
    });
    const plain = () => screen.getByRole('heading', { name: 'Net worth along the plan' });
    renderWithQuery(<PlannerCompare hidden={false} />);
    await ready();
    await user.click(screen.getByRole('button', { name: 'Run history' }));
    await screen.findByLabelText('The start of 15/02/2002');
    // Run history again, and while it runs a click on the results still on screen.
    held = true;
    await user.click(screen.getByRole('button', { name: 'Run history' }));
    await user.click(screen.getByLabelText('The start of 15/02/2002'));
    windows.shift()?.(answer(PATH));
    expect(
      await screen.findByRole('heading', {
        name: 'Net worth along the plan: The start of 15/02/2002',
      }),
    ).toBeVisible();
    studies.shift()?.(answer(STUDY_RESULT));
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: 'Run history' })).toBeEnabled();
    });
    expect(plain()).toBeVisible();
    // One click shown, a second still asked, then Back before its answer.
    await user.click(screen.getByLabelText('The start of 15/02/2002'));
    windows.shift()?.(answer(PATH));
    await screen.findByRole('button', { name: 'Back to the plan as typed' });
    await user.click(screen.getByLabelText('The start of 15/03/2002'));
    await user.click(screen.getByRole('button', { name: 'Back to the plan as typed' }));
    windows.shift()?.(answer(PATH));
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(plain()).toBeVisible();
  });
});
