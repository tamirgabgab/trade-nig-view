import { useRef, useState } from 'react';

import { ALL_PROFILES, useAccountActions, useAccounts, type Account } from '../api/accounts.ts';
import { errorText } from '../api/client.ts';
import { useProfiles, type ProfileId } from '../api/strategies.ts';
import research from '../research/Research.module.css';
import { AccountDetail } from './AccountDetail.tsx';
import styles from './Agents.module.css';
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
  const [profile, setProfile] = useState<Choice>('position');
  const [picked, setPicked] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [updating, setUpdating] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const list = accounts.data ?? [];
  const portfolio = profile === 'portfolio';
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
            ? 'Nothing new has closed: every account and board is up to date.'
            : `Ran ${String(step.accounts)} account(s) and made ${String(step.boards)} board(s) again.`,
        );
      },
      (e: unknown) => {
        setUpdating(false);
        setStatus(errorText(e));
      },
    );
  };
  const close = () => {
    setStarting(false);
    opener.current?.focus();
  };

  return (
    <div className={styles.agents}>
      <div className={research.page}>
        <div className={styles.actions}>
          <button type="button" className={styles.primary} disabled={updating} onClick={update}>
            {updating ? 'Updating…' : 'Update now'}
          </button>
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
          {ALL_PROFILES.map((id) => {
            const a = live(id);
            return (
              <li key={id}>
                <button
                  type="button"
                  className={styles.item}
                  aria-current={id === profile ? 'true' : undefined}
                  onClick={() => {
                    setProfile(id);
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
                setProfile('portfolio');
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
            {account === null && <p className={research.note}>No portfolio yet.</p>}
            <button
              ref={opener}
              type="button"
              className={styles.primary}
              aria-expanded={starting}
              onClick={() => {
                setStarting(true);
              }}
            >
              Start a portfolio
            </button>
          </div>
        )}
        {account === null ? (
          !portfolio && (
            <div className={styles.actions}>
              <p className={research.note}>No {label(profile)} account yet.</p>
              <button
                ref={opener}
                type="button"
                className={styles.primary}
                aria-expanded={starting}
                onClick={() => {
                  setStarting(true);
                }}
              >
                Start an account
              </button>
            </div>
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
                    {portfolio ? a.name : a.model} · from {a.start} ·{' '}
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
          profile={profile}
          label={label(profile)}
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
        {account.profit != null
          ? `${shekels(account.profit, true)} (${signedPercent(pct)})`
          : 'Flat until its first session'}
      </span>
    </>
  );
}
