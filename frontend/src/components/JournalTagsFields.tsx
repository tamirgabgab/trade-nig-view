import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { TAG_GROUPS, useJournalTags, useTagActions, type TagGroup } from '../api/journal.ts';
import { useUiStore } from '../store/uiStore.ts';
import { askFirst } from './askFirst.ts';
import { Button } from './Button.tsx';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import own from './JournalPanel.module.css';
import styles from './SettingsDialog.module.css';

/**
 * Settings › Day trading › Journal tags (LP3, ADR 0151): the setup, mistake and emotion lists the
 * Record decision form and the Journal tab pick from. Saved at once (beside the journal, not in
 * the settings document): a rename keeps the decisions that hold the tag; a delete asks first,
 * and Undo in its message puts the tag back with them.
 */
export function JournalTagsFields() {
  const tags = useJournalTags();
  const actions = useTagActions();
  const showToast = useUiStore((s) => s.showToast);
  const failed = (e: unknown) => {
    useUiStore.getState().showError(`The tag could not be changed: ${errorText(e)}`);
  };
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Journal tags</legend>
      {tags.isError && <p role="alert">No tags: {errorText(tags.error)}</p>}
      {TAG_GROUPS.map(([group, name]) => (
        <fieldset key={group} className={own.tagGroup} aria-label={`${name} tags`}>
          <legend>{name}</legend>
          {(tags.data ?? [])
            .filter((t) => t.group === group)
            .map((t) => (
              <span key={t.id} className={own.tag}>
                <input
                  type="text"
                  aria-label={`Rename ${t.name}`}
                  defaultValue={t.name}
                  maxLength={40}
                  size={Math.max(6, t.name.length)}
                  onBlur={(event) => {
                    const next = event.target.value.trim();
                    if (next === '' || next === t.name) {
                      event.target.value = t.name;
                      return;
                    }
                    actions.rename.mutate(
                      { id: t.id, name: next },
                      {
                        onError: (e) => {
                          event.target.value = t.name;
                          failed(e);
                        },
                      },
                    );
                  }}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') event.currentTarget.blur();
                  }}
                />
                <span title="Decisions holding it">{format(t.uses, 'count')}</span>
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label={`Delete ${t.name}`}
                  onClick={() => {
                    askFirst({
                      title: `Delete the tag “${t.name}”?`,
                      message: `${format(t.uses, 'count')} decisions lose it. Undo in the next message puts it back.`,
                      confirmLabel: 'Delete tag',
                      run: () => {
                        actions.remove.mutate(t.id, {
                          onSuccess: (gone) => {
                            showToast(`Deleted tag: ${t.name}`, () => {
                              actions.create.mutate(
                                {
                                  group: gone.tag.group,
                                  name: gone.tag.name,
                                  decisions: gone.decisions,
                                },
                                { onError: failed },
                              );
                            });
                          },
                          onError: failed,
                        });
                      },
                    });
                  }}
                >
                  ×
                </Button>
              </span>
            ))}
          <AddTag group={group} name={name} onError={failed} />
        </fieldset>
      ))}
      <p className={styles.hint}>
        A tag is a label on a decision: adding, renaming or deleting one changes none of its
        numbers. The number beside a tag is the decisions holding it.
      </p>
    </fieldset>
  );
}

function AddTag({
  group,
  name,
  onError,
}: {
  group: TagGroup;
  name: string;
  onError: (e: unknown) => void;
}) {
  const { create } = useTagActions();
  const [text, setText] = useState('');
  return (
    <form
      className={own.tag}
      onSubmit={(event) => {
        event.preventDefault();
        create.mutate(
          { group, name: text.trim() },
          {
            onSuccess: () => {
              setText('');
            },
            onError,
          },
        );
      }}
    >
      <input
        type="text"
        aria-label={`New ${name.toLowerCase()} tag`}
        placeholder="New tag"
        maxLength={40}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
        }}
      />
      <Button size="sm" type="submit" disabled={text.trim() === '' || create.isPending}>
        Add
      </Button>
    </form>
  );
}
