import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { DEFAULT_HOME, usePlannerHomeStore } from '../../store/plannerHomeStore.ts';
import { DEFAULT_WITHDRAW } from '../../store/plannerStore.ts';
import { useUiStore } from '../../store/uiStore.ts';
import { PlannerHomeCosts } from '../PlannerHomeCosts.tsx';
import { PlannerWithdrawHome } from '../PlannerWithdrawHome.tsx';

describe('LawFee', () => {
  it('says beside the Apartment tab’s percentage where the law’s fee is, and opens it', async () => {
    usePlannerHomeStore.setState({ home: DEFAULT_HOME });
    render(<PlannerHomeCosts />);
    expect(screen.getByText(/The most the law allows, track by track/)).toHaveTextContent(
      'The early-repayment fee here is one percentage, paid at the sale. The most the law allows, track by track, is in the Mortgage tab.',
    );
    await userEvent.setup().click(screen.getByRole('button', { name: 'Mortgage tab' }));
    expect(useUiStore.getState().pageTabs['planner']).toBe('mortgage');
  });

  it('is in Withdraw only for an apartment with a loan', () => {
    const home = { ...DEFAULT_WITHDRAW.home, include: true };
    const { rerender } = render(
      <PlannerWithdrawHome home={{ ...home, loan: 0 }} set={() => undefined} />,
    );
    expect(screen.queryByRole('button', { name: 'Mortgage tab' })).toBeNull();
    rerender(<PlannerWithdrawHome home={{ ...home, loan: 500_000 }} set={() => undefined} />);
    expect(screen.getByRole('button', { name: 'Mortgage tab' })).toBeVisible();
  });
});
