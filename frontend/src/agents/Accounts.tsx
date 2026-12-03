import { useRef, useState } from 'react';

import { useAccountActions, useAccounts, type Account } from '../api/accounts.ts';
import { errorText } from '../api/client.ts';
import { useProfiles, type ProfileId } from '../api/strategies.ts';
import research from '../research/Research.module.css';
import { AccountDetail } from './AccountDetail.tsx';
import styles from './Agents.module.css';
import { shekels, signedPercent } from './ticketText.ts';
import { StartAccountPanel } from './StartAccountPanel.tsx';

const PROFILES: readonly ProfileId[] = ['position', 'long_term', 'swing', 'day'];

/**
 * The Accounts tab (AG2, ADR 0090): the four profiles as cards, each with its live account (or a
 * start), the chosen one below with its earlier accounts; Update now runs every account and board
 * that is due, as the automatic run does.
 */
export function Accounts() {
  const accounts = useAccounts();
  const actions = useAccountActions();
  const labels = useProfiles().data ?? [];
  const [profile, setProfile] = useState<ProfileId>('position');
  const [picked, setPicked] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [updating, setUpdating] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const list = accounts.data ?? [];
  const label = (id: ProfileId) => labels.find((p) => p.id === id)?.label ?? id;
  // A profile's account: its newest not retired.
  const live = (id: ProfileId) => list.find((a) => a.profile === id && a.status !== 'retired');
  const mine = list.filter((a) => a.profile === profile);
  const account = mine.find((a) => a.id === picked) ?? live(profile) ?? null;
  const earlier = mine.filter((a) => a.status === 'retired');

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
          {PROFILES.map((id) => {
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
        </ul>
        {account === null ? (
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
            <h3 className={styles.muted}>Earlier {label(profile)} accounts</h3>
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
                    {a.model} · from {a.start} ·{' '}
                    {a.profit != null ? shekels(a.profit, true) : 'no run'}
                  </button>
                </li>
              ))}
            </ul>
          </nav>
        )}
      </div>
      {starting && (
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
        {account.profit != null
          ? `${shekels(account.profit, true)} (${signedPercent(pct)})`
          : 'Flat until its first session'}
      </span>
    </>
  );
}
