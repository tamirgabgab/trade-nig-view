import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { useAssistantInfo, type Effort, type ModelId } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import { makeReview, useReviews, type Review } from '../api/claudeReviews.ts';
import { useProfiles, type ProfileId } from '../api/strategies.ts';
import { ClaudeOptions } from '../components/ClaudeOptions.tsx';
import { usageText } from '../components/claudeUsage.ts';
import research from '../research/Research.module.css';
import { useStrategyStore } from '../store/strategyStore.ts';
import styles from './Agents.module.css';
import { agoText, statusText } from './reviewText.ts';

const PROFILES: readonly ProfileId[] = ['position', 'long_term', 'swing', 'day'];

function ReviewCard({ review: r, label }: { review: Review; label: string }) {
  const info = useAssistantInfo();
  const legend = [
    ...Object.entries(r.records).map(([k, name]) => `record ${k.toUpperCase()}: ${name}`),
    ...Object.entries(r.symbols).map(([k, symbol]) => `symbol ${k.toUpperCase()}: ${symbol}`),
  ];
  return (
    <article className={styles.ticket} aria-label={`Review of ${r.made_at.slice(0, 10)}`}>
      <h3 className={styles.ticketTitle}>
        {r.made_at.slice(0, 16).replace('T', ' ')} UTC{' '}
        <span className={styles.muted}>
          {r.since === null ? 'since each record started' : `since ${r.since.slice(0, 10)}`}
        </span>
      </h3>
      <p>{r.summary}</p>
      {r.observations.length > 0 && (
        <>
          <h4>Observations</h4>
          <ul>
            {r.observations.map((o, i) => (
              <li key={i}>{o}</li>
            ))}
          </ul>
        </>
      )}
      <h4>Hypotheses</h4>
      <ul>
        {r.hypotheses.map((h) => (
          <li key={h.family}>
            <strong>{h.name}</strong>: {h.why}
            <br />
            <span className={styles.muted}>{statusText(h, label)} · saved as an Idea</span>
          </li>
        ))}
      </ul>
      {legend.length > 0 && (
        <p className={styles.muted}>Claude read letters, not names: {legend.join(' · ')}</p>
      )}
      <p className={styles.muted}>
        {usageText(
          r.usage,
          info.data?.models.find((m) => m.id === r.usage.model)?.label ?? r.usage.model,
        )}
      </p>
    </article>
  );
}

/**
 * The Reviews tab (AG7, ADR 0098): on demand, Claude reviews a profile's paper records since its
 * previous review (letters for the symbols and the records, no date and no holdout) and proposes
 * one to three hypotheses; each is saved as an Idea and walked forward on the profile's
 * leaderboard, every configuration counted as a trial. Claude changes no account, model or board.
 */
export function Reviews() {
  const profiles = useProfiles().data ?? [];
  const [profile, setProfile] = useState<ProfileId>(() => useStrategyStore.getState().profile);
  const info = useAssistantInfo();
  const reviews = useReviews(profile);
  const client = useQueryClient();
  const [model, setModel] = useState<ModelId>('claude-opus-5-5');
  const [effort, setEffort] = useState<Effort>('medium');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const label = profiles.find((p) => p.id === profile)?.label ?? profile;
  const list = reviews.data ?? [];
  const last = list[0];
  const [now] = useState(Date.now);

  const review = () => {
    setPending(true);
    setError(null);
    makeReview(profile, model, effort)
      .then(
        () => client.invalidateQueries({ queryKey: ['reviews', profile] }),
        (e: unknown) => {
          setError(errorText(e));
        },
      )
      .finally(() => {
        setPending(false);
      });
  };

  return (
    <div className={research.panel}>
      <div className={research.bar}>
        <div className={research.group} role="group" aria-label="Profile">
          {PROFILES.map((id) => (
            <button
              key={id}
              type="button"
              className={research.choice}
              aria-pressed={profile === id}
              onClick={() => {
                setProfile(id);
                setError(null);
              }}
            >
              {profiles.find((p) => p.id === id)?.label ?? id}
            </button>
          ))}
        </div>
        {info.data?.enabled !== false && (
          <>
            <ClaudeOptions
              models={info.data?.models ?? []}
              model={model}
              effort={effort}
              onModel={setModel}
              onEffort={setEffort}
            />
            <button
              type="button"
              className={styles.button}
              disabled={pending || info.data === undefined}
              onClick={review}
            >
              Review now
            </button>
          </>
        )}
      </div>
      <p className={research.note}>
        {last === undefined
          ? `No review of the ${label} profile yet.`
          : `Last review ${agoText(last.made_at, now)}.`}{' '}
        Claude reads the profile&apos;s live account, the portfolios that hold its models and its
        forward paper agents since the last review, what they measured forward, what the
        reconciliation found and the board, never a symbol, a date or the holdout. It changes
        nothing; its hypotheses are walked forward and counted as the profile&apos;s trials.
      </p>
      {info.data?.enabled === false && (
        <p className={research.note}>
          Claude is off: put ANTHROPIC_API_KEY=&lt;your key&gt; in the .env file to review. The
          reviews made before stay below.
        </p>
      )}
      {pending && (
        <p className={research.note} role="status">
          Claude is reviewing the {label} profile…
        </p>
      )}
      {error !== null && (
        <p className={research.error} role="alert">
          {error}
        </p>
      )}
      {reviews.isError && (
        <p className={research.error} role="alert">
          {errorText(reviews.error)}
        </p>
      )}
      {list.map((r) => (
        <ReviewCard key={r.id} review={r} label={label} />
      ))}
    </div>
  );
}
