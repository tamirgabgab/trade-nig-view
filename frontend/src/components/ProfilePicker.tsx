import { PROFILE_IDS, useProfiles, type ProfileId } from '../api/strategies.ts';
import { SegmentedControl } from './SegmentedControl.tsx';

/** The names until the backend's have loaded (they are the same). */
const NAMES: Record<ProfileId, string> = {
  day: 'Day',
  swing: 'Swing',
  position: 'Position',
  long_term: 'Long-term',
};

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
}: {
  value: ProfileId;
  onChange: (profile: ProfileId) => void;
  label?: string;
  className?: string | undefined;
}) {
  const profiles = useProfiles().data ?? [];
  return (
    <SegmentedControl
      label={label}
      className={className}
      options={PROFILE_IDS.map((id) => ({
        value: id,
        label: profiles.find((p) => p.id === id)?.label ?? NAMES[id],
      }))}
      value={value}
      onChange={onChange}
      manual
    />
  );
}
