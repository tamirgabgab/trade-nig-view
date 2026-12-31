import { Button } from '../../components/Button.tsx';
import { keepMortgage, useMortgageStore, type MortgageForm } from '../../store/mortgageStore.ts';
import { useUiStore } from '../../store/uiStore.ts';
import { undoable } from '../scenarioState.ts';

/** Opens the Mortgage tab with a loan of another screen in it; Undo puts back the one it had. */
export function MortgageOpen({
  loan,
  from,
  size = 'md',
  label,
}: {
  /** null: there is no such loan. */
  loan: Partial<MortgageForm> | null;
  /** Where it is from, for the message. */
  from: string;
  size?: 'sm' | 'md';
  /** The accessible name, where a few of them are on screen. */
  label?: string;
}) {
  return (
    <Button
      size={size}
      aria-label={label}
      disabled={loan === null}
      onClick={() => {
        if (loan === null) return;
        undoable(
          `The Mortgage tab has the loan of ${from}.`,
          () => {
            useMortgageStore.getState().update(loan);
            useMortgageStore.getState().setMode('repay');
          },
          keepMortgage,
        );
        useUiStore.getState().openPage('planner', 'mortgage');
      }}
    >
      Repay early, or invest?
    </Button>
  );
}
