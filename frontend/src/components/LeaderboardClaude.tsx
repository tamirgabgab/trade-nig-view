import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { useAssistantInfo, type Usage } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import {
  proposeFamilies,
  removeFamily,
  type Leaderboard,
  type ProfileId,
} from '../api/leaderboard.ts';
import { ClaudeOptions } from './ClaudeOptions.tsx';
import { ClaudeMeter } from './ClaudeMeter.tsx';
import { usageText } from './claudeUsage.ts';
import f from './ForecastPanel.module.css';
import styles from './StrategyPanel.module.css';
import { Button } from './Button.tsx';
import { ReasonDialog } from './ReasonDialog.tsx';
import { useClaudeChoice } from './useClaudeChoice.ts';

const COUNTS = [1, 2, 3];

/**
 * Claude's families on a profile's leaderboard (P4 B7b, ADR 0051): it sees the families already
 * there and a goal, no data and no result; each family it proposes is walked forward like the
 * built-in ones (its first two numbers moved by -50% to +50%). The added families, Claude's and the
 * research agent's (BT4), are listed and can be removed, with the user's reason.
 */
export function LeaderboardClaude({
  profile,
  families,
  running,
}: {
  profile: ProfileId;
  families: Leaderboard['families'];
  running: boolean;
}) {
  const info = useAssistantInfo();
  const client = useQueryClient();
  const [count, setCount] = useState(2);
  const [goal, setGoal] = useState('');
  const { model, effort, setModel, setEffort } = useClaudeChoice('leaderboard');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [usage, setUsage] = useState<Usage | null>(null);
  const models = info.data?.models ?? [];
  const refresh = () => client.invalidateQueries({ queryKey: ['leaderboard', profile] });
  const added = families.filter((fam) => fam.claude || fam.research);
  const [removing, setRemoving] = useState<(typeof families)[number] | null>(null);

  const propose = () => {
    setPending(true);
    setError(null);
    proposeFamilies(profile, { count, goal: goal.trim(), model, effort })
      .then(
        (r) => {
          setUsage(r.usage);
          void refresh();
        },
        (e: unknown) => {
          setError(errorText(e));
        },
      )
      .finally(() => {
        setPending(false);
      });
  };

  return (
    <div>
      {added.length > 0 && (
        <ul className={f.note}>
          {added.map((fam) => (
            <li key={fam.id}>
              {fam.name} ({fam.claude ? 'Claude' : 'Research agent'}, {fam.points} points):{' '}
              {fam.description}{' '}
              <button
                type="button"
                className={styles.link}
                disabled={running}
                onClick={() => {
                  setRemoving(fam);
                }}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
      {removing !== null && (
        <ReasonDialog
          title="Remove the family"
          message={`Remove “${removing.name}”, and its rows from the last run?`}
          confirmLabel="Remove the family"
          onSubmit={(reason) => removeFamily(profile, removing.id, reason).then(refresh)}
          onClose={() => {
            setRemoving(null);
          }}
        />
      )}
      {/* Claude off: said once, at the top of the tab (UX3). */}
      {info.data?.enabled === false ? null : (
        <>
          <div className={styles.actions}>
            <label className={f.field}>
              Families
              <select
                value={count}
                onChange={(event) => {
                  setCount(Number(event.target.value));
                }}
              >
                {COUNTS.map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
            <ClaudeOptions
              models={models}
              model={model}
              effort={effort}
              onModel={setModel}
              onEffort={setEffort}
            />
          </div>
          <label className={styles.stack}>
            Looking for (optional)
            <input
              value={goal}
              maxLength={500}
              onChange={(event) => {
                setGoal(event.target.value);
              }}
            />
          </label>
          <Button
            size="sm"
            disabled={pending || running || info.data === undefined}
            onClick={propose}
          >
            Ask Claude for families
          </Button>
          <p className={f.note}>
            Claude sees the families above and your words, no data and no result; Run then walks its
            families like the others, every point counted.
          </p>
        </>
      )}
      {info.data?.enabled === true && <ClaudeMeter pending={pending} />}
      {pending && (
        <p className={f.note} role="status">
          Claude is proposing families…
        </p>
      )}
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      {usage !== null && (
        <p className={f.note}>
          {usageText(usage, models.find((m) => m.id === usage.model)?.label ?? usage.model)}
        </p>
      )}
    </div>
  );
}
