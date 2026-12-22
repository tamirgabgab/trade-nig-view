import { Button } from '../components/Button.tsx';
import {
  TABLES,
  getPath,
  resetFrom,
  savedFrom,
  type FollowTarget,
} from '../store/plannerFollow.ts';
import {
  PLANNER_DEFAULTS,
  sanitizePlanner,
  type PlannerSettings,
} from '../store/plannerSettings.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/**
 * A Planner form's "Save as my default" and "Reset to app default" (DEF8, ADR 0138): they write
 * the form's `group` of fields, or the app's defaults of them, into Settings › Planner (the tax
 * rates' section there is Tax), the one source, and those fields follow it again. Whole numbers are rounded; a value Settings does not
 * take (more worlds than it allows, say) is not saved, and stays the form's own.
 */
export function PlannerDefaultButtons({
  target,
  group,
}: {
  target: FollowTarget;
  group: readonly string[];
}) {
  const write = (save: boolean) => {
    const { planner, set } = useSettingsStore.getState();
    const fields = TABLES[target];
    const form = usePlannerStore.getState()[target];
    const next = save
      ? savedFrom(planner, form, group, fields)
      : resetFrom(planner, PLANNER_DEFAULTS, group, fields);
    // A value Settings does not take (more worlds than it allows) stays the form's own.
    const kept = keptWhereValid(next, planner);
    const taken = group.filter((path) => {
      const key = fields[path] ?? '';
      return Object.is(getPath(kept, key), getPath(next, key));
    });
    set({ planner: kept });
    usePlannerStore.getState().refollow(target, taken);
    const taxed = group.some((path) => path.startsWith('taxes.'));
    const message = !save
      ? 'Back to the app’s default.'
      : taken.length < group.length
        ? 'Saved as my default, but for a value out of Settings › Planner’s range.'
        : `Saved as my default; also in Settings › Planner${taxed ? ' and Tax' : ''}.`;
    useUiStore.getState().showToast(message);
  };
  return (
    <div>
      <Button
        size="sm"
        onClick={() => {
          write(true);
        }}
      >
        Save as my default
      </Button>{' '}
      <Button
        size="sm"
        onClick={() => {
          write(false);
        }}
      >
        Reset to app default
      </Button>
    </div>
  );
}

/** `next`'s fields Settings takes; `before`'s where it does not. */
function keptWhereValid(next: PlannerSettings, before: PlannerSettings): PlannerSettings {
  const clean = sanitizePlanner(next);
  const keys = Object.keys(next) as (keyof PlannerSettings)[];
  return Object.fromEntries(
    keys.map((k) => [
      k,
      JSON.stringify(clean[k]) === JSON.stringify(next[k]) ? next[k] : before[k],
    ]),
  ) as PlannerSettings;
}
