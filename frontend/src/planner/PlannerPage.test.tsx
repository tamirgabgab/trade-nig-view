import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useIssuerStore } from '../store/issuerStore.ts';
import { sanitizeHome, usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import { readSame, sanitizePersisted, usePlannerStore } from '../store/plannerStore.ts';
import { HOME_RESULT, TAX_PRESETS } from '../test/plannerHomeBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { useUiStore } from '../store/uiStore.ts';
import { PlannerPage } from './PlannerPage.tsx';
import { applyScenario, captureScenario } from './scenarioState.ts';

beforeEach(() => {
  useUiStore.setState({ pageTabs: {} });
  usePlannerStore.setState({ ...sanitizePersisted(null) });
  usePlannerHomeStore.setState({ ...sanitizeHome(null) });
});

describe('PlannerPage', () => {
  it('asks once, for both tabs, before option B is replaced', async () => {
    const user = userEvent.setup();
    stubApi({ '/api/planner/tax-presets': { body: TAX_PRESETS } });
    usePlannerStore.setState({ same: readSame(false) });
    usePlannerHomeStore.setState({ other: { ...sanitizeHome(null).home, price: 3_000_000 } });
    renderWithQuery(<PlannerPage className={undefined} />);
    await screen.findByRole('tabpanel', { name: 'Market' });
    const box = (tab: string) =>
      within(screen.getByRole('tabpanel', { name: tab, hidden: true })).getByRole('checkbox', {
        name: 'Option B is the same as option A',
        hidden: true,
      });
    await user.click(box('Market'));
    await user.click(screen.getByRole('tab', { name: 'Apartment' }));
    // The question opened in the Market tab is the same one here, and one answer closes it.
    await user.click(screen.getByRole('button', { name: 'Replace option B with option A' }));
    expect(box('Apartment')).toBeChecked();
    await user.click(screen.getByRole('tab', { name: 'Market' }));
    expect(box('Market')).toBeChecked();
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: 'Replace option B with option A', hidden: true }),
    ).not.toBeInTheDocument();
  });

  it('drops a tab’s results when its forms become another option’s or a loaded scenario’s', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/home': { body: HOME_RESULT },
    });
    renderWithQuery(<PlannerPage className={undefined} />);
    await user.click(screen.getByRole('tab', { name: 'Apartment' }));
    const home = () => screen.getByRole('tabpanel', { name: 'Apartment' });
    const results = () => screen.queryByText('First payment', { selector: 'dt' });
    const run = async () => {
      const button = within(home()).getByRole('button', { name: 'Run' });
      await vi.waitFor(() => {
        expect(button).toBeEnabled();
      });
      await user.click(button);
      await vi.waitFor(() => {
        expect(results()).toBeVisible();
      });
    };
    await run();
    // Apart, the numbers stay while option A is still the one on screen.
    await user.click(
      within(home()).getByRole('checkbox', { name: 'Option B is the same as option A' }),
    );
    expect(results()).toBeVisible();
    await user.click(within(home()).getByRole('radio', { name: 'Option B' }));
    expect(results()).not.toBeInTheDocument();

    await run();
    act(() => {
      applyScenario(captureScenario(TAX_PRESETS));
    });
    expect(results()).not.toBeInTheDocument();
    expect(usePlannerStore.getState().slot).toBe('a');
  });

  it('runs nothing before what the user confirmed of each security is read (RM1)', async () => {
    let answer: (response: Response | Promise<Response>) => void = () => undefined;
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/ledger/securities': () =>
        new Promise((resolve) => {
          answer = resolve;
        }),
    });
    const market = () => screen.queryByRole('tabpanel', { name: 'Market' });
    const { unmount } = renderWithQuery(<PlannerPage className={undefined} />);
    expect(market()).toBeNull();
    const issuers = { TEVA: { kind: 'share', country: 'IL' } };
    answer(jsonResponse(issuers));
    await vi.waitFor(() => {
      expect(market()).toBeVisible();
    });
    expect(useIssuerStore.getState().issuers).toEqual(issuers);
    expect(screen.queryByText(/could not be read/)).toBeNull();
    unmount();
    // When it fails, the page works and says what its plans count instead.
    renderWithQuery(<PlannerPage className={undefined} />);
    answer(jsonResponse({ detail: 'no' }, 500));
    expect(await screen.findByText(/could not be read/)).toBeVisible();
    expect(market()).toBeVisible();
    useIssuerStore.setState({ issuers: {} });
  });

  it('leads a comparison’s error to its input, on the other tab and option (UX7)', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/planner/tax-presets': { body: TAX_PRESETS },
      '/api/planner/run': () =>
        jsonResponse(
          {
            status: 422,
            detail: 'The equity cannot exceed the price',
            code: 'invalid_plan',
            field: 'b.home_equity',
          },
          422,
        ),
    });
    usePlannerStore.setState({ same: readSame(false) });
    renderWithQuery(<PlannerPage className={undefined} />);
    await user.click(screen.getByRole('tab', { name: 'Compare' }));
    const compare = within(screen.getByRole('tabpanel', { name: 'Compare' })).getByRole('button', {
      name: 'Compare',
    });
    await vi.waitFor(() => {
      expect(compare).toBeEnabled();
    });
    await user.click(compare);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'The equity cannot exceed the price',
    );
    await user.click(screen.getByRole('button', { name: 'Go to the field (option B)' }));
    expect(screen.getByRole('tab', { name: 'Apartment' })).toHaveAttribute('aria-selected', 'true');
    expect(usePlannerStore.getState().slot).toBe('b');
    await vi.waitFor(() => {
      expect(screen.getByRole('spinbutton', { name: 'Equity ₪' })).toHaveFocus();
    });
    expect(useUiStore.getState().view).toBe('planner');
  });
});
