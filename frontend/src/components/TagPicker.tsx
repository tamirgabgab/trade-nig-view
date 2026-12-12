import { TAG_GROUPS, type JournalTag } from '../api/journal.ts';
import own from './JournalPanel.module.css';

/**
 * The journal's tags as checkboxes (LP3, ADR 0151): one row per group (setup, mistake,
 * emotion), the picked ones checked. A group with no tags yet says where to add them.
 */
export function TagPicker({
  tags,
  ready,
  value,
  onChange,
  label,
}: {
  tags: readonly JournalTag[];
  /** The tags are read (not loading, not failed): only then is an empty group "none yet". */
  ready: boolean;
  value: readonly number[];
  onChange: (ids: number[]) => void;
  label: string;
}) {
  return (
    <div role="group" aria-label={label}>
      {TAG_GROUPS.map(([group, name]) => {
        const mine = tags.filter((t) => t.group === group);
        return (
          <fieldset key={group} className={own.tagGroup}>
            <legend>{name}</legend>
            {ready && mine.length === 0 && (
              <span>none yet (Settings › Day trading › Journal tags)</span>
            )}
            {mine.map((t) => (
              <label key={t.id} className={own.tag}>
                <input
                  type="checkbox"
                  checked={value.includes(t.id)}
                  onChange={(event) => {
                    onChange(
                      event.target.checked ? [...value, t.id] : value.filter((v) => v !== t.id),
                    );
                  }}
                />
                {t.name}
              </label>
            ))}
          </fieldset>
        );
      })}
    </div>
  );
}
