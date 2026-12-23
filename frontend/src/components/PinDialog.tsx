import { Cable } from 'lucide-react';
import { useCallback, useContext, useMemo } from 'react';
import { createPortal } from 'react-dom';

import type { Interval } from '../api/bars.ts';
import { type Block, type SchematicEdit, type Template, useTemplates } from '../api/schematic.ts';
import styles from './PinDialog.module.css';
import { pinChoices } from './pinChoices.ts';
import { RememberedNames } from './rememberedNames.ts';
import type { PinRef } from './Schematic.tsx';
import { SearchDialog } from './SearchDialog.tsx';

const NONE = [] as const;

/** What a state machine remembers (LK14), as a block. */
const nameBlock = (name: string): Template => ({
  group: 'Remembered',
  text: `@${name}`,
  label: `@${name}`,
  name: 'Remembered by the state machine',
  kind: 'number',
  takes: [],
});

/** The list that an input of an edited drawing opens (LK13): what fits it, searched. */
export function PinDialog({
  at,
  blocks,
  loose,
  interval,
  error,
  onEdit,
  onClose,
}: {
  at: PinRef;
  blocks: readonly Block[];
  loose: readonly number[];
  interval: Interval;
  /** Why the last choice cannot be. */
  error: string | null;
  onEdit: (edit: SchematicEdit) => void;
  onClose: () => void;
}) {
  const { data, error: failed } = useTemplates(interval);
  const reading = data === undefined && failed === null;
  const remembered = useContext(RememberedNames);
  const templates = useMemo(
    () => [...remembered.map(nameBlock), ...(data ?? NONE)],
    [remembered, data],
  );
  // Nothing before the blocks are in: Enter would take the words typed as an expression.
  const search = useCallback(
    (query: string) => (reading ? [] : pinChoices(at, blocks, loose, templates, query)),
    [at, blocks, loose, templates, reading],
  );
  const text = blocks[at.block]?.text ?? '';
  return createPortal(
    <SearchDialog
      title={`Input of ${text}`}
      icon={<Cable size={16} />}
      inputLabel="Search blocks"
      listLabel="Blocks that fit"
      placeholder="A name, a number, or an expression, e.g. rsi, 30, close > open"
      search={search}
      itemKey={(c) => c.key}
      renderItem={(c) => (
        <>
          <code className={styles.label}>{c.label}</code>
          <span className={styles.name}>{c.name}</span>
        </>
      )}
      onPick={({ give }) => {
        onEdit({ do: 'wire', ...at, between: false, ...give });
      }}
      onClose={onClose}
      notice={
        error === null ? null : (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )
      }
      status={() => failed?.message ?? (reading ? 'Reading the blocks…' : null)}
    />,
    document.body,
  );
}
