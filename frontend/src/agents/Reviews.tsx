import { useQueryClient } from '@tanstack/react-query';
import { ScrollText } from 'lucide-react';
import { useState } from 'react';

import { useAssistantInfo } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import { makeReview, useReviews } from '../api/claudeReviews.ts';
import { useProfiles } from '../api/strategies.ts';
import { ClaudeOff } from '../components/ClaudeOff.tsx';
import { ClaudeOptions } from '../components/ClaudeOptions.tsx';
import { ClaudeMeter } from '../components/ClaudeMeter.tsx';
import { EmptyState } from '../components/EmptyState.tsx';
import { ProfilePicker } from '../components/ProfilePicker.tsx';
import research from '../research/Research.module.css';
import { useProfileStore } from '../store/profileStore.ts';
import { ReviewCard } from './ReviewCard.tsx';
import { agoText } from './reviewText.ts';
import { Button } from '../components/Button.tsx';
import { useClaudeChoice } from '../components/useClaudeChoice.ts';

/**
 * The Reviews tab (AG7, ADR 0098): on demand, Claude reviews a profile's paper records since its
 * previous review (letters for the symbols and the records, no date and no holdout) and proposes
 * one to three hypotheses; each is saved as an Idea and walked forward on the profile's
 * leaderboard, every configuration counted as a trial. Claude changes no account, model or board.
 */
export function Reviews() {
  const profiles = useProfiles().data ?? [];
  const profile = useProfileStore((s) => s.profile);
  const info = useAssistantInfo();
  const reviews = useReviews(profile);
  const client = useQueryClient();
  const { model, effort, setModel, setEffort } = useClaudeChoice('reviews');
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
        <ProfilePicker
          label="Profile"
          value={profile}
          onChange={(id) => {
            useProfileStore.getState().setProfile(id);
            setError(null);
          }}
        />
        {info.data?.enabled !== false && (
          <>
            <ClaudeOptions
              models={info.data?.models ?? []}
              model={model}
              effort={effort}
              onModel={setModel}
              onEffort={setEffort}
            />
            <Button disabled={pending || info.data === undefined} onClick={review}>
              Review now
            </Button>
          </>
        )}
      </div>
      <div className={research.page}>
        <p className={research.note}>
          {last !== undefined && `Last review ${agoText(last.made_at, now)}. `}
          Claude reads the profile&apos;s live account, the portfolios with its models and its
          forward paper agents since the last review, their forward results, the reconciliation and
          the recommendations; never symbols, dates or the holdout. It changes nothing; its
          hypotheses are walked forward and counted as the profile&apos;s trials.
        </p>
        {info.data?.enabled === false && <ClaudeOff to="review the records" />}
        {info.data?.enabled === true && <ClaudeMeter pending={pending} />}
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
        {reviews.isSuccess && last === undefined && !pending && (
          <EmptyState
            icon={<ScrollText size={24} />}
            action={
              info.data?.enabled === true
                ? { label: `Review the ${label} profile`, onClick: review }
                : undefined
            }
          >
            No review of the {label} profile yet.
          </EmptyState>
        )}
        {list.map((r) => (
          <ReviewCard key={r.id} review={r} label={label} />
        ))}
      </div>
    </div>
  );
}
