import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { createPortal } from 'react-dom';

import { ApiError, errorText } from '../api/client.ts';
import { TRACKED_KEY, trackPlan, type WithdrawSimulateRequest } from '../api/planner.ts';
import { Button } from '../components/Button.tsx';
import { NameDialog } from '../components/NameDialog.tsx';
import { useUiStore } from '../store/uiStore.ts';
import { untrackable } from './withdraw.ts';

/** Withdraw's "Track this plan" (TY10): Simulate's request saved under a name with its fan, then
 *  the Track tab to put down its actual balances. */
export function PlannerTrackButton({
  request,
  disabled,
}: {
  request: WithdrawSimulateRequest;
  disabled: boolean;
}) {
  const client = useQueryClient();
  const [naming, setNaming] = useState(false);
  const why = untrackable(request);
  return (
    <>
      <Button
        disabled={disabled || why !== null}
        title={
          why ??
          'Save the plan with its fan, to put down its actual balances month by month on the Track tab'
        }
        onClick={() => {
          setNaming(true);
        }}
      >
        Track this plan
      </Button>
      {naming &&
        // On body: the button sits in Withdraw's form, and a form inside a form submits the page.
        createPortal(
          <NameDialog
            title="Track this plan"
            label="Name"
            initial={`Plan from ${request.start}`}
            submitLabel="Track plan"
            onClose={() => {
              setNaming(false);
            }}
            onSubmit={async (name) => {
              try {
                const plan = await trackPlan(name, request);
                client.setQueryData([...TRACKED_KEY, plan.name], plan);
                await client.invalidateQueries({ queryKey: TRACKED_KEY, exact: true });
                const ui = useUiStore.getState();
                ui.openPage('planner', 'track');
                ui.showToast(`Tracking ${plan.name}: put down its balances month by month.`);
                return null;
              } catch (cause) {
                if (cause instanceof ApiError && cause.status === 409) {
                  return `A tracked plan is already named ${name}: choose another name.`;
                }
                return errorText(cause);
              }
            }}
          />,
          document.body,
        )}
    </>
  );
}
