import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { LEDGER_KEY, ledgerStart, useLedgerAccounts, type LedgerStart } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import panel from '../components/IndicatorSettingsPanel.module.css';
import { format } from '../components/formatNumber.ts';
import { ModalShell } from '../components/ModalShell.tsx';
import { usePlannerStore } from '../store/plannerStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Planner.module.css';
import { shekels } from './plannerFormat.ts';

/** The Planner's most assets in a mix (`MarketRequest.assets`). */
const MOST_ASSETS = 60;

/** The Market or Withdraw form filled from `start`, with an Undo in the toast; or why not. */
function fill(target: 'market' | 'withdraw', start: LedgerStart): string | null {
  const { form, withdraw, update, setWithdraw } = usePlannerStore.getState();
  const value = Math.round(start.value);
  const days = [...form.deposits.map((d) => d.date), ...form.recurring.map((r) => r.start)];
  const day = days.filter((d) => d !== '').sort()[0];
  if (value <= 0) return 'These accounts are worth nothing today.';
  if (target === 'market' && day === undefined) {
    return 'Enter the plan’s first deposit day first: the portfolio’s value goes in on it.';
  }
  // The mix as the holdings weigh today (the plan normalises the weights, 2 decimals do): a
  // weight that rounds to 0 is refused by the plan, and so are more than its most assets.
  const mix = start.assets
    .map((a) => ({
      symbol: a.symbol,
      weight: Math.round(a.weight * 100) / 100,
      currency: a.currency,
      dividendYield: 0,
    }))
    .filter((a) => a.weight > 0);
  const dropped = start.assets.length - Math.min(mix.length, MOST_ASSETS);
  const undo = () => {
    const { assets, deposits, recurring } = form;
    const { source, capital, costShare, bought } = withdraw;
    update(target === 'market' ? { assets, deposits, recurring } : { assets });
    if (target === 'withdraw') setWithdraw({ source, capital, costShare, bought });
  };
  update({ assets: mix.slice(0, MOST_ASSETS) }); // the largest first
  if (target === 'market') {
    // Today's value as one deposit on the plan's first day; the series are dropped.
    update({ deposits: [{ date: day ?? '', amount: value, time: '' }], recurring: [] });
  } else {
    setWithdraw({
      source: 'capital',
      capital: value,
      bought: '', // another capital's day
      ...(start.cost_share_pct === null
        ? {}
        : { costShare: Math.round(start.cost_share_pct * 100) / 100 }),
    });
  }
  const notes = [
    ...start.warnings,
    ...(start.left_out.length > 0
      ? [`No bars, so out of the mix (still in the value): ${start.left_out.join(', ')}.`]
      : []),
    ...(dropped > 0
      ? [
          `The ${format(dropped, 'count')} smallest holdings are left out of the mix (still in the value).`,
        ]
      : []),
    ...(target === 'withdraw' && start.cost_share_pct === null
      ? ['A lot’s cost is unknown: the cost share was kept.']
      : []),
  ];
  const message = [`Filled from the portfolio: ${shekels(value)}.`, ...notes].join(' ');
  useUiStore.getState().showToast(message, undo);
  return null;
}

/**
 * "Start from my portfolio" (XY16, answers 5 to 7): the accounts picked (at first the ones that
 * trade) fill the mix and today's value into the Market or the Withdraw form, editable after.
 */
export function PlannerPortfolioStart({ target }: { target: 'market' | 'withdraw' }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <div className={styles.start}>
        <Button
          size="sm"
          onClick={() => {
            setOpen(true);
          }}
        >
          Start from my portfolio
        </Button>
      </div>
      {open && (
        <StartDialog
          target={target}
          onClose={() => {
            setOpen(false);
          }}
        />
      )}
    </>
  );
}

function StartDialog({ target, onClose }: { target: 'market' | 'withdraw'; onClose: () => void }) {
  const accounts = useLedgerAccounts();
  const defaults = useQuery({
    queryKey: [...LEDGER_KEY, 'start'],
    queryFn: () => ledgerStart(),
  });
  const [picked, setPicked] = useState<number[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const chosen = picked ?? defaults.data?.accounts ?? [];
  const failed = error ?? (defaults.error === null ? null : errorText(defaults.error));
  const real = (accounts.data ?? []).filter((a) => a.kind !== 'model');
  const go = () => {
    setBusy(true);
    setError(null);
    ledgerStart(chosen)
      .then((start) => {
        if (start.assets.length === 0) {
          setError('None of these accounts holds a symbol with bars.');
          return;
        }
        const refused = fill(target, start);
        if (refused === null) onClose();
        else setError(refused);
      })
      .catch((cause: unknown) => {
        setError(errorText(cause));
      })
      .finally(() => {
        setBusy(false);
      });
  };
  return (
    <ModalShell
      title="Start from my portfolio"
      onClose={onClose}
      guide="guide-planner#start-from-my-portfolio"
    >
      <p className={styles.note}>
        {target === 'market'
          ? 'Today’s value of the accounts picked becomes one deposit on the plan’s first day, and their holdings the mix.'
          : 'Today’s value of the accounts picked becomes the starting capital, their lots’ cost the cost share, and their holdings the mix.'}
      </p>
      <fieldset className={styles.section}>
        <legend>Accounts</legend>
        {real.length === 0 && <p className={styles.note}>The ledger has no account yet.</p>}
        {real.map((a) => (
          <label key={a.id} className={panel.check}>
            <input
              type="checkbox"
              checked={chosen.includes(a.id)}
              onChange={(e) => {
                setPicked(
                  e.target.checked ? [...chosen, a.id] : chosen.filter((id) => id !== a.id),
                );
              }}
            />
            {a.name}
          </label>
        ))}
      </fieldset>
      {failed !== null && (
        <p className={styles.note} role="alert">
          {failed}
        </p>
      )}
      <div className={confirm.actions}>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="primary" disabled={busy || chosen.length === 0} onClick={go}>
          Fill the plan
        </Button>
      </div>
    </ModalShell>
  );
}
