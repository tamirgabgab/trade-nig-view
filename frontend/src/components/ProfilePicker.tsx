import { PROFILE_IDS, useProfiles, type ProfileId } from '../api/strategies.ts';
import { SegmentedControl } from './SegmentedControl.tsx';

/** The names until the backend's have loaded (they are the same). */
const NAMES: Record<ProfileId, string> = {
  day: 'Day',
  swing: 'Swing',
  position: 'Position',
  long_term: 'Long-term',
};

const PORTFOLIO = 'portfolio' as const;

/**
 * The four trader profiles as one segmented strip (UX3), Day → Long-term, wherever a screen picks
 * one: the Strategy tab, the Leaderboard, Recommendations and Reviews. A switch reloads the screen
 * (and drops the Strategy tab's draft), so the arrows only move the focus: Enter or Space picks.
 */
export function ProfilePicker({
  value,
  onChange,
  label = 'Trader profile',
  className,
  portfolio = false,
  onPortfolio,
}: {
  value: ProfileId;
  onChange: (profile: ProfileId) => void;
  label?: string;
  className?: string | undefined;
  /** The trend portfolio is chosen, not `value` (the Leaderboard's fifth choice, BT2). */
  portfolio?: boolean;
  /** Offers the trend portfolio after the four. */
  onPortfolio?: () => void;
}) {
  const profiles = useProfiles().data ?? [];
  return (
    <SegmentedControl
      label={label}
      className={className}
      options={[
        ...PROFILE_IDS.map((id) => ({
          value: id,
          label: profiles.find((p) => p.id === id)?.label ?? NAMES[id],
        })),
        ...(onPortfolio === undefined ? [] : [{ value: PORTFOLIO, label: 'Portfolio' }]),
      ]}
      value={portfolio ? PORTFOLIO : value}
      onChange={(chosen) => {
        if (chosen === PORTFOLIO) onPortfolio?.();
        else onChange(chosen);
      }}
      manual
    />
  );
}
