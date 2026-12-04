import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { useAssistantInfo, type Effort, type ModelId } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import { makeReview, useReviews } from '../api/claudeReviews.ts';
import { useProfiles, type ProfileId } from '../api/strategies.ts';
import { ClaudeOptions } from '../components/ClaudeOptions.tsx';
import research from '../research/Research.module.css';
import { useStrategyStore } from '../store/strategyStore.ts';
import styles from './Agents.module.css';
import { ReviewCard } from './ReviewCard.tsx';
import { agoText } from './reviewText.ts';

const PROFILES: readonly ProfileId[] = ['position', 'long_term', 'swing', 'day'];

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
      <div className={research.page}>
        <p className={research.note}>
          {last === undefined
            ? `No review of the ${label} profile yet.`
            : `Last review ${agoText(last.made_at, now)}.`}{' '}
          Claude reads the profile&apos;s live account, the portfolios with its models and its
          forward paper agents since the last review, their forward results, the reconciliation and
          the board; never symbols, dates or the holdout. It changes nothing; its hypotheses are
          walked forward and counted as the profile&apos;s trials.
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
    </div>
  );
}
