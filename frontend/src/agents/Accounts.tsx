import { Gain } from '../components/Gain.tsx';
import { Briefcase, Wallet } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { useAccountActions, useAccountModels, useAccounts, type Account } from '../api/accounts.ts';
import { errorText } from '../api/client.ts';
import { PROFILE_IDS, useProfiles, type ProfileId } from '../api/strategies.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { EmptyState } from '../components/EmptyState.tsx';
import research from '../research/Research.module.css';
import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { AccountDetail } from './AccountDetail.tsx';
import styles from './Agents.module.css';
import { FormulaBadge } from './FormulaChanges.tsx';
import { shekels, signedPercent } from './ticketText.ts';
import { StartAccountPanel } from './StartAccountPanel.tsx';
import { StartPortfolioPanel } from './StartPortfolioPanel.tsx';

/** A card: a profile's account, or the portfolios (AG4). */
type Choice = ProfileId | 'portfolio';

/**
 * The Accounts tab (AG2, ADR 0090): the four profiles as cards, each with its live account (or a
 * start), and the Portfolio card (AG4): several models on one capital, each portfolio named. The
 * chosen card's account is below with its earlier ones; Update now runs every account and board
 * that is due, as the automatic run does.
 */
export function Accounts() {
  const accounts = useAccounts();
  const actions = useAccountActions();
  const labels = useProfiles().data ?? [];
  // The profiles' cards share the one current profile (UX3); Portfolio is this tab's own.
  const shared = useProfileStore((s) => s.profile);
  const [portfolio, setPortfolio] = useState(false);
  const profile: Choice = portfolio ? 'portfolio' : shared;
  const [picked, setPicked] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [updating, setUpdating] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  /** The model the start panel opens on (from a saved model, UX6); null: its newest. */
  const [model, setModel] = useState<string | null>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const list = accounts.data ?? [];
  const models = useAccountModels(shared).data;
  // Opened from a saved model (UX6): its profile's card, the start panel on it.
  const go = useUiStore((s) => s.agentsGo);
  const [took, setTook] = useState<number | null>(null);
  if (go?.tab === 'accounts' && go.seq !== took) {
    setTook(go.seq);
    setPortfolio(false);
    setPicked(null);
    setModel(go.model);
    setStarting(true);
  }
  useEffect(() => {
    if (go?.tab === 'accounts') useUiStore.setState({ agentsGo: null });
  }, [go]);
  // A paper account's marker on the chart (LP2): that account, on its card.
  const row = useUiStore((s) => s.rowGo);
  const [rowTook, setRowTook] = useState(0);
  const marked = row?.place === 'account' ? list.find((a) => a.id === row.id) : undefined;
  if (row !== null && marked !== undefined && row.seq !== rowTook) {
    setRowTook(row.seq);
    setPortfolio(marked.portfolio);
    setPicked(marked.id);
    setStarting(false);
  }
  // No row of its journal to go to: taken here (BT4); a row is taken by its table.
  useEffect(() => {
    if (row?.place === 'account' && row.row === null && row.seq === rowTook) {
      useUiStore.setState({ rowGo: null });
    }
  }, [row, rowTook]);
  const markedProfile = marked?.portfolio === false ? marked.profile : null;
  useEffect(() => {
    if (markedProfile !== null) useProfileStore.getState().setProfile(markedProfile);
  }, [markedProfile, rowTook]);
  const label = (id: Choice) =>
    id === 'portfolio' ? 'Portfolio' : (labels.find((p) => p.id === id)?.label ?? id);
  // A profile's account: its newest not retired (a portfolio is not a profile's).
  const live = (id: ProfileId) =>
    list.find((a) => !a.portfolio && a.profile === id && a.status !== 'retired');
  const mine = list.filter((a) =>
    portfolio ? a.portfolio : !a.portfolio && a.profile === profile,
  );
  const running = mine.filter((a) => a.status !== 'retired');
  const account = mine.find((a) => a.id === picked) ?? running[0] ?? null;
  const earlier = mine.filter((a) => a.status === 'retired');
  const portfolios = list.filter((a) => a.portfolio && a.status !== 'retired').length;

  const update = () => {
    setUpdating(true);
    setStatus(null);
    actions.update().then(
      (step) => {
        setUpdating(false);
        setStatus(
          step.accounts + step.boards === 0
            ? 'Nothing new has closed: every account and its recommendations are up to date.'
            : `Ran ${String(step.accounts)} account(s) and read ${String(step.boards)} profile(s)' recommendations again.`,
        );
      },
      (e: unknown) => {
        setUpdating(false);
        setStatus(errorText(e));
      },
    );
  };
  const open = () => {
    setModel(null);
    setStarting(true);
  };
  const close = () => {
    setStarting(false);
    opener.current?.focus();
  };
  // Why an account cannot start (UX6): said beside the disabled button, not after the form.
  const blocked =
    models !== undefined && !models.some((m) => m.edge)
      ? `No ${label(shared)} model beats buy-and-hold or cuts risk: save one from its leaderboard.`
      : null;
  const taken = profile !== 'portfolio' && live(profile) !== undefined;

  return (
    <div className={styles.agents}>
      <div className={research.page}>
        <div className={styles.actions}>
          <Button size="sm" disabled={updating} onClick={update}>
            {updating ? 'Updating…' : 'Update now'}
          </Button>
          <span className={styles.muted} role="status">
            {status ??
              'The accounts run by themselves while ChartLab runs: at each closed bar of their model.'}
          </span>
        </div>
        {accounts.isError && (
          <p className={research.error} role="alert">
            {errorText(accounts.error)}
          </p>
        )}
        <ul className={styles.cards} aria-label="Profiles">
          {PROFILE_IDS.map((id) => {
            const a = live(id);
            return (
              <li key={id}>
                <button
                  type="button"
                  className={styles.item}
                  aria-current={id === profile ? 'true' : undefined}
                  onClick={() => {
                    useProfileStore.getState().setProfile(id);
                    setPortfolio(false);
                    setPicked(null);
                  }}
                >
                  <strong>{label(id)}</strong>{' '}
                  {a === undefined ? (
                    <span className={styles.muted}>No account</span>
                  ) : (
                    <Card account={a} />
                  )}
                </button>
              </li>
            );
          })}
          <li>
            <button
              type="button"
              className={styles.item}
              aria-current={portfolio ? 'true' : undefined}
              onClick={() => {
                setPortfolio(true);
                setPicked(null);
              }}
            >
              <strong>Portfolio</strong>{' '}
              <span className={styles.muted}>
                {portfolios === 0 ? 'No portfolio' : `${String(portfolios)} running`}
              </span>
            </button>
          </li>
        </ul>
        {portfolio && (
          <div className={styles.actions}>
            {running.length > 1 && (
              <nav aria-label="Portfolios">
                <ul className={styles.cards}>
                  {running.map((a) => (
                    <li key={a.id}>
                      <button
                        type="button"
                        className={styles.item}
                        aria-current={a.id === account?.id ? 'true' : undefined}
                        onClick={() => {
                          setPicked(a.id);
                        }}
                      >
                        <strong>{a.name}</strong> <Card account={a} />
                      </button>
                    </li>
                  ))}
                </ul>
              </nav>
            )}
            {account === null ? (
              <EmptyState
                icon={<Briefcase size={24} />}
                action={{
                  label: 'Start a portfolio',
                  onClick: open,
                  expanded: starting,
                }}
                actionRef={opener}
              >
                No portfolio yet: several saved models on one capital. A trend portfolio opens from
                its row in Strategy › Leaderboard › Portfolio.
              </EmptyState>
            ) : (
              <Button ref={opener} size="sm" aria-expanded={starting} onClick={open}>
                Start a portfolio
              </Button>
            )}
          </div>
        )}
        {account === null ? (
          !portfolio && (
            <EmptyState
              icon={<Wallet size={24} />}
              action={{
                label: 'Start an account',
                onClick: open,
                expanded: starting,
                blocked,
              }}
              actionRef={opener}
            >
              No {label(profile)} account yet.
            </EmptyState>
          )
        ) : (
          <AccountDetail
            key={account.id}
            account={account}
            onRetired={(reset) => {
              setPicked(null);
              setStarting(reset);
            }}
          />
        )}
        {earlier.length > 0 && (
          <nav aria-label="Earlier accounts">
            <h3 className={styles.muted}>
              {portfolio ? 'Earlier portfolios' : `Earlier ${label(profile)} accounts`}
            </h3>
            <ul className={styles.tickets}>
              {earlier.map((a) => (
                <li key={a.id}>
                  <button
                    type="button"
                    className={styles.item}
                    aria-current={a.id === account?.id ? 'true' : undefined}
                    onClick={() => {
                      setPicked(a.id);
                    }}
                  >
                    {portfolio ? a.name : a.model} · from {formatDay(a.start)} ·{' '}
                    {a.profit != null ? shekels(a.profit, true) : 'no run'}
                  </button>
                </li>
              ))}
            </ul>
          </nav>
        )}
      </div>
      {starting && portfolio && (
        <StartPortfolioPanel
          onClose={close}
          onStarted={(started: Account) => {
            setPicked(started.id);
            close();
          }}
        />
      )}
      {starting && profile !== 'portfolio' && (
        <StartAccountPanel
          // A model asked for while the panel is open starts it again on that model.
          key={`${profile}:${model ?? ''}`}
          profile={profile}
          model={model}
          label={label(profile)}
          taken={taken}
          onClose={close}
          onStarted={(started: Account) => {
            setPicked(started.id);
            close();
          }}
        />
      )}
    </div>
  );
}

function Card({ account }: { account: Account }) {
  const pct = account.profit != null ? (100 * account.profit) / account.capital : null;
  return (
    <>
      <span>{shekels(account.equity ?? account.capital)}</span>{' '}
      <span className={styles.muted}>
        {account.status === 'paused' ? 'Paused · ' : ''}
        {account.status === 'stopped' ? 'Stopped · ' : ''}
        {account.profit != null ? (
          <Gain
            value={account.profit}
            text={`${shekels(account.profit, true)} (${signedPercent(pct)})`}
          />
        ) : (
          'Flat until its first session'
        )}
      </span>{' '}
      <FormulaBadge account={account} />
    </>
  );
}
